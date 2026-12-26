"""sql_server_discovery.py - Driver pemindaian PC server SQL Server di
jaringan (LAN maupun Wi-Fi), tanpa dependency pihak ketiga.

Implementasi memakai SQL Server Resolution Protocol ("SSRP"), protokol
UDP resmi Microsoft yang didokumentasikan sebagai [MS-SQLR]:
https://learn.microsoft.com/en-us/openspecs/windows_protocols/mc-sqlr/

Ringkasan protokol (dikutip dari spesifikasi [MS-SQLR] di atas):
- Klien mengirim 1 byte CLNT_BCAST_EX (0x02) via UDP broadcast ke port
  1434 untuk menemukan SEMUA instance SQL Server di jaringan yang sama,
  atau CLNT_UCAST_EX (0x03) via UDP unicast ke satu host tertentu bila
  alamat IP server sudah diketahui (mis. saat broadcast diblokir AP
  isolation pada sebagian jaringan Wi-Fi).
- Setiap PC yang menjalankan service "SQL Server Browser" akan membalas
  dengan SVR_RESP: 1 byte (0x05) + panjang data (2 byte, little-endian)
  + string data berisi pasangan "Token;Nilai;" per instance, dipisah
  ";;" antar-instance (ServerName, InstanceName, IsClustered, Version,
  tcp=<port>, np=<pipe name>, dst).

Hanya memakai modul stdlib (`socket`), sehingga kompatibel dengan Python
3.8.x di Windows 7 SP1 (lihat build.py: WIN7_MAX_PY).

SYARAT AGAR PEMINDAIAN BERHASIL (bukan bug aplikasi ini bila kosong):
1. Service "SQL Server Browser" harus AKTIF di PC server (wajib untuk
   named instance; opsional untuk default instance).
2. Firewall Windows di PC server harus mengizinkan UDP masuk di port
   1434 (lihat juga TCP port instance SQL Server itu sendiri, biasanya
   1433, agar koneksi sesungguhnya via pyodbc dapat berhasil).
3. Jaringan Wi-Fi harus mengizinkan broadcast/multicast antar klien.
   Sebagian access point menerapkan "client/AP isolation" yang akan
   membuat hasil pemindaian broadcast selalu kosong walau SQL Server
   berjalan; pada kondisi ini gunakan `extra_targets` untuk memindai
   alamat IP tertentu secara unicast (CLNT_UCAST_EX).
"""
from __future__ import annotations

import socket
import time
from dataclasses import dataclass

SSRP_PORT = 1434
_CLNT_BCAST_EX = b"\x02"
_CLNT_UCAST_EX = b"\x03"
_SVR_RESP = 0x05

# Catatan [MS-SQLR] App. A <4>: implementasi Windows menunggu hingga 1
# detik untuk CLNT_UCAST_EX dan sekitar itu untuk CLNT_BCAST_EX sebelum
# dianggap tidak ada balasan. Default di bawah sedikit lebih longgar agar
# cukup untuk Wi-Fi yang latensinya lebih tinggi daripada LAN kabel.
DEFAULT_TIMEOUT_SECONDS = 2.5


@dataclass
class DiscoveredSqlServer:
    server_name: str = ""
    instance_name: str = ""
    is_clustered: str = ""
    version: str = ""
    tcp_port: str = ""
    np_pipe: str = ""
    source_ip: str = ""
    raw: str = ""

    @property
    def display_name(self) -> str:
        """Format 'SERVER\\INSTANCE', atau 'SERVER' saja bila instance
        default (MSSQLSERVER) atau nama instance tidak diketahui."""
        if self.instance_name and self.instance_name.upper() != "MSSQLSERVER":
            return f"{self.server_name}\\{self.instance_name}"
        return self.server_name or self.source_ip

    @property
    def connect_target(self) -> str:
        """Nilai siap-pakai untuk field 'server' pada config.SQL_SERVER.
        Jika port TCP diketahui dari hasil pindai, port disertakan
        eksplisit (format 'SERVER,PORT' / 'SERVER\\INSTANCE,PORT') -- ini
        sintaks resmi ODBC Driver for SQL Server, lihat dokumentasi
        Microsoft "Connecting from Linux or macOS" / connection string
        keywords: 'Server=servername,port_number'. Dengan port eksplisit,
        koneksi tidak lagi bergantung pada service SQL Server Browser
        tetap aktif saat aplikasi benar-benar connect.
        """
        base = self.display_name
        if self.tcp_port:
            return f"{base},{self.tcp_port}"
        return base


def _parse_resp_data(raw: str, source_ip: str) -> list[DiscoveredSqlServer]:
    """Pecah RESP_DATA ([MS-SQLR] 2.2.5) menjadi daftar instance.
    Setiap instance berupa pasangan 'Token;Nilai;' berurutan, diakhiri
    ';;' sebelum instance berikutnya."""
    results: list[DiscoveredSqlServer] = []
    for chunk in raw.split(";;"):
        chunk = chunk.strip(";")
        if not chunk:
            continue
        tokens = chunk.split(";")
        pairs = dict(zip(tokens[0::2], tokens[1::2]))
        if not pairs.get("ServerName"):
            continue
        results.append(DiscoveredSqlServer(
            server_name=pairs.get("ServerName", ""),
            instance_name=pairs.get("InstanceName", ""),
            is_clustered=pairs.get("IsClustered", ""),
            version=pairs.get("Version", ""),
            tcp_port=pairs.get("tcp", ""),
            np_pipe=pairs.get("np", ""),
            source_ip=source_ip,
            raw=chunk,
        ))
    return results


def _decode_resp_data(payload: bytes) -> str:
    """RESP_DATA adalah string MBCS (code page ANSI Windows aktif).
    'mbcs' hanya tersedia sebagai codec di Python pada Windows; di OS
    lain (dev/testing di Linux/macOS) turun ke latin-1 agar byte apa pun
    tetap bisa dipetakan 1:1 tanpa exception."""
    try:
        return payload.decode("mbcs")
    except (LookupError, UnicodeDecodeError):
        return payload.decode("latin-1", errors="replace")


def discover_sql_servers(
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    broadcast_addresses: tuple[str, ...] = ("255.255.255.255",),
    extra_targets: tuple[str, ...] = (),
) -> list[DiscoveredSqlServer]:
    """Pindai SQL Server di jaringan LAN/WiFi yang sama.

    Args:
        timeout: total waktu (detik) menunggu balasan sebelum berhenti.
        broadcast_addresses: alamat broadcast tujuan CLNT_BCAST_EX.
            Default '255.255.255.255' (broadcast terbatas) biasanya
            cukup untuk satu subnet LAN/WiFi yang sama.
        extra_targets: alamat IP spesifik untuk dipindai via unicast
            (CLNT_UCAST_EX) -- berguna bila broadcast diblokir jaringan
            Wi-Fi (AP/client isolation) namun IP PC server sudah
            diketahui.

    Returns:
        List DiscoveredSqlServer. List kosong berarti tidak ada balasan
        dalam batas waktu -- BUKAN exception, karena ini kondisi
        jaringan/layanan yang valid (lihat syarat di docstring modul).
    """
    discovered: dict[tuple[str, str, str], DiscoveredSqlServer] = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

        for addr in broadcast_addresses:
            try:
                sock.sendto(_CLNT_BCAST_EX, (addr, SSRP_PORT))
            except OSError:
                continue
        for addr in extra_targets:
            try:
                sock.sendto(_CLNT_UCAST_EX, (addr, SSRP_PORT))
            except OSError:
                continue

        deadline = time.monotonic() + max(timeout, 0.1)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            sock.settimeout(remaining)
            try:
                data, (ip, _port) = sock.recvfrom(65535)
            except socket.timeout:
                break
            except OSError:
                break
            if len(data) < 3 or data[0] != _SVR_RESP:
                continue
            resp_size = int.from_bytes(data[1:3], "little")
            payload = data[3:3 + resp_size]
            text = _decode_resp_data(payload)
            for inst in _parse_resp_data(text, ip):
                key = (inst.server_name.lower(), inst.instance_name.lower(), ip)
                discovered[key] = inst
    finally:
        sock.close()
    return list(discovered.values())
