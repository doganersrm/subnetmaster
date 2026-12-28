#!/usr/bin/env python3
"""SubnetMaster: IPv4 ağlarını alt ağlara bölen komut satırı aracı.

    python subnetmaster.py                       soru sorarak ilerler
    python subnetmaster.py 192.168.1.0/24 4      doğrudan sonucu yazar
"""
from __future__ import annotations

import argparse
import csv
import ipaddress
import os
import sys
from dataclasses import dataclass
from itertools import islice
from pathlib import Path

SHOWN = 32          # ekranda gösterilen en çok satır
MAX_SAVED = 2 ** 20  # dosyaya yazılan en çok alt ağ


class SubnetError(ValueError):
    """Kullanıcıya gösterilecek hata."""


# -------------------------
# Hesaplama
# -------------------------
def usable_hosts(prefix: int) -> int:
    """/31 (RFC 3021) ve /32'de bütün adresler kullanılabilir."""
    return 2 ** (32 - prefix) - (2 if prefix < 31 else 0)


@dataclass(frozen=True)
class Plan:
    """Bir ağın eşit alt ağlara bölünmesi. Alt ağlar istendikçe üretilir, bellekte tutulmaz."""

    network: ipaddress.IPv4Network
    count: int   # istenen alt ağ sayısı
    prefix: int  # alt ağların maskesi

    @property
    def available(self) -> int:
        return 2 ** (self.prefix - self.network.prefixlen)

    @property
    def hosts(self) -> int:
        return usable_hosts(self.prefix)

    def subnets(self):
        return islice(self.network.subnets(new_prefix=self.prefix), self.count)


def parse_network(text: str) -> ipaddress.IPv4Network:
    """'192.168.1.0/24', '192.168.1.0/255.255.255.0' veya '192.168.1.0 24' biçimlerini kabul eder."""
    text = "/".join(text.replace("/", " ").split())
    if "/" not in text:
        raise SubnetError("Maske eksik. Örnek: 192.168.1.0/24")
    try:
        return ipaddress.IPv4Network(text, strict=False)
    except ValueError:
        raise SubnetError(f"“{text}” geçerli bir IPv4 ağı değil. Örnek: 192.168.1.0/24") from None


def make_plan(network: ipaddress.IPv4Network, count: int) -> Plan:
    if count < 1:
        raise SubnetError("Alt ağ sayısı en az 1 olmalı.")
    prefix = network.prefixlen + (count - 1).bit_length()
    if prefix > 32:
        raise SubnetError(f"{network} en çok {group(network.num_addresses)} alt ağa bölünebilir.")
    return Plan(network, count, prefix)


def usable_range(net: ipaddress.IPv4Network) -> tuple[str, str]:
    edge = 1 if net.prefixlen < 31 else 0
    return str(net[edge]), str(net[-1 - edge])


def broadcast(net: ipaddress.IPv4Network) -> str:
    return str(net.broadcast_address) if net.prefixlen < 31 else "–"


def to_binary(address) -> str:
    return ".".join(f"{octet:08b}" for octet in ipaddress.IPv4Address(address).packed)


def group(value: int) -> str:
    return f"{value:,}".replace(",", ".")


# -------------------------
# Ekran
# -------------------------
class Style:
    def __init__(self, enabled: bool):
        self.enabled = enabled

    def __call__(self, code: str, text) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else str(text)


HEAD, NETWORK, HOST, DIM, OK, BAD = "1;36", "36", "33", "2", "32", "31"


def color_supported() -> bool:
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return False
    if os.name == "nt":
        os.system("")  # Windows konsolunda renk kodlarını açar
    return True


def split_binary(address, prefix: int, style: Style) -> str:
    """İkilik gösterim; ağ bitleri ve host bitleri ayrı renkte."""
    text, bits, out = to_binary(address), 0, ["", ""]
    for char in text:
        out[bits >= prefix] += char
        bits += char != "."
    return style(NETWORK, out[0]) + style(HOST, out[1])


def print_plan(plan: Plan, style: Style) -> None:
    net = plan.network
    mask = ipaddress.IPv4Network(f"0.0.0.0/{plan.prefix}").netmask
    print()
    print(style(HEAD, f"{net}  →  {group(plan.count)} × /{plan.prefix}"))
    print(f"Maske          {mask}   {style(DIM, f'wildcard {ipaddress.IPv4Address(int(mask) ^ 0xFFFFFFFF)}')}")
    print(f"Ağ başına      {group(plan.hosts)} kullanılabilir adres")
    print(f"Toplam         {group(plan.hosts * plan.count)} kullanılabilir adres")
    if plan.available > plan.count:
        print(f"Boşta kalan    {group(plan.available - plan.count)} adet /{plan.prefix}")
    print(f"Bitler         {split_binary(net.network_address, plan.prefix, style)}   "
          f"{style(NETWORK, 'ağ')} / {style(HOST, 'host')}")
    print()

    rows = []
    for i, sub in enumerate(islice(plan.subnets(), SHOWN), 1):
        rows.append((group(i), str(sub), " – ".join(usable_range(sub)), broadcast(sub)))
    titles = ("#", "Ağ", "Kullanılabilir aralık", "Yayın")
    widths = [max(len(r[c]) for r in [titles, *rows]) for c in range(4)]
    print(style("1", "  ".join(t.rjust(w) if c == 0 else t.ljust(w)
                               for c, (t, w) in enumerate(zip(titles, widths))).rstrip()))
    print(style(DIM, "  ".join("─" * w for w in widths)))
    for r in rows:
        print("  ".join((style(DIM, r[0].rjust(widths[0])), style(NETWORK, r[1].ljust(widths[1])),
                         r[2].ljust(widths[2]), r[3])))
    if plan.count > SHOWN:
        hint = " Tamamı için dosyaya kaydedin." if plan.count <= MAX_SAVED else ""
        print(style(DIM, f"… {group(plan.count - SHOWN)} alt ağ daha.{hint}"))
    print()


def print_detail(plan: Plan, number: int, style: Style) -> None:
    if not 1 <= number <= plan.count:
        raise SubnetError(f"1 ile {group(plan.count)} arasında bir alt ağ numarası yazın.")
    base = int(plan.network.network_address) + (number - 1) * 2 ** (32 - plan.prefix)
    sub = ipaddress.IPv4Network((base, plan.prefix))
    first, last = usable_range(sub)
    print()
    print(style(HEAD, f"Alt ağ {group(number)}  {sub}"))
    for name, value in (("Ağ adresi", str(sub.network_address)), ("Maske", str(sub.netmask)), ("İlk adres", first),
                        ("Son adres", last), ("Yayın", broadcast(sub))):
        bits = "" if value == "–" else split_binary(value, plan.prefix, style)
        print(f"{name:<11}{value:<17}{bits}")
    print()


# -------------------------
# Dosya
# -------------------------
def save(plan: Plan, path: Path) -> int:
    """Uzantı .csv ise tablo, değilse ayrıntılı metin yazar. Yazılan alt ağ sayısını döndürür."""
    if plan.count > MAX_SAVED:
        raise SubnetError(f"Dosyaya en çok {group(MAX_SAVED)} alt ağ yazılabilir.")
    try:
        if path.suffix.lower() == ".csv":
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                out = csv.writer(f, delimiter=";")
                out.writerow(("No", "Ağ", "Maske", "İlk adres", "Son adres", "Yayın", "Kullanılabilir adres"))
                for i, sub in enumerate(plan.subnets(), 1):
                    out.writerow((i, sub, sub.netmask, *usable_range(sub), broadcast(sub), plan.hosts))
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"{plan.network} ağı, {plan.count} alt ağ, /{plan.prefix}\n\n")
                for i, sub in enumerate(plan.subnets(), 1):
                    first, last = usable_range(sub)
                    f.write(f"Alt ağ {i}: {sub}\n")
                    for name, value in (("Ağ adresi", sub.network_address), ("Maske", sub.netmask),
                                        ("İlk adres", first), ("Son adres", last), ("Yayın", broadcast(sub))):
                        bits = "" if value == "–" else f"({to_binary(value)})"
                        f.write(f"  {name:<21}{value!s:<17}{bits}".rstrip() + "\n")
                    f.write(f"  {'Kullanılabilir adres':<21}{plan.hosts}\n\n")
    except OSError as e:
        raise SubnetError(f"Dosya yazılamadı: {e.strerror or e}") from None
    return plan.count


# -------------------------
# Çalıştırma
# -------------------------
def ask(question: str, convert, style: Style):
    """Geçerli bir yanıt gelene kadar aynı soruyu sorar."""
    while True:
        try:
            return convert(input(question).strip())
        except SubnetError as e:
            print(style(BAD, e))


def to_count(text: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise SubnetError("Bir tam sayı yazın. Örnek: 4") from None


def interactive(style: Style) -> None:
    print(style(HEAD, "SubnetMaster") + style(DIM, "  IPv4 alt ağ hesaplayıcı"))
    while True:
        network = ask("\nAğ (örn. 192.168.1.0/24): ", parse_network, style)
        plan = ask("Kaç alt ağ: ", lambda text: make_plan(network, to_count(text)), style)
        print_plan(plan, style)
        while True:
            print(style(DIM, "detay <no>   kaydet [dosya]   yeni   çıkış"))
            command, _, value = input("> ").strip().partition(" ")
            command, value = command.lower(), value.strip()
            try:
                if command in ("yeni", "reset"):
                    break
                if command in ("çıkış", "cikis", "exit", "quit"):
                    return
                if command in ("detay", "detail"):
                    print_detail(plan, to_count(value), style)
                elif command in ("kaydet", "save"):
                    path = Path(value or "subnet_info.txt").expanduser()
                    if path.exists() and input(f"{path} zaten var. Üzerine yazılsın mı? (e/h): ").strip().lower() != "e":
                        continue
                    count = save(plan, path)
                    print(style(OK, f"{group(count)} alt ağ kaydedildi: {path.resolve()}"))
                elif command:
                    print(style(BAD, f"“{command}” komutu yok."))
            except SubnetError as e:
                print(style(BAD, e))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="IPv4 ağını eşit alt ağlara böler. Parametresiz çalışınca soru sorar.")
    parser.add_argument("ag", nargs="?", help="ağ, örn. 192.168.1.0/24")
    parser.add_argument("sayi", nargs="?", type=int, default=1, help="alt ağ sayısı (varsayılan 1)")
    parser.add_argument("-d", "--detay", type=int, metavar="NO", help="bu numaralı alt ağın ikilik ayrıntısı")
    parser.add_argument("-k", "--kaydet", type=Path, metavar="DOSYA", help=".txt veya .csv dosyasına yazar")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser.parse_args(argv)
    style = Style(color_supported())
    try:
        if args.ag is None:
            interactive(style)
            return 0
        plan = make_plan(parse_network(args.ag), args.sayi)
        print_plan(plan, style)
        if args.detay is not None:
            print_detail(plan, args.detay, style)
        if args.kaydet:
            print(style(OK, f"{group(save(plan, args.kaydet))} alt ağ kaydedildi: {args.kaydet.resolve()}"))
    except SubnetError as e:
        print(style(BAD, e), file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
