# SubnetMaster

Bir IPv4 ağını istediğiniz sayıda alt ağa bölen komut satırı aracı. Ağ ve host bitlerini renkle ayırır, sonucu metin veya CSV olarak kaydeder.

<img src="docs/etkilesimli.png" width="720" alt="192.168.1.0/24 ağının 4 alt ağa bölünmesi ve ikinci alt ağın ikilik ayrıntısı">

## Neler yapar?

- Uygun maskeyi kendisi bulur, her alt ağın kullanılabilir aralığını ve yayın adresini listeler
- Toplam adres sayısını, wildcard maskesini ve boşta kalan alt ağları gösterir
- Ağı `192.168.1.0/24`, `192.168.1.0/255.255.255.0` veya `192.168.1.0 24` biçiminde kabul eder
- `/31` ve `/32` ağları doğru hesaplar
- Milyonlarca alt ağda da beklemeden sonuç verir; ekrana ilk 32'sini yazar

## Çalıştırma

Python 3.8 veya üzeri yeterlidir, ek kütüphane gerekmez. Windows, Linux ve macOS'ta çalışır.

```bash
git clone https://github.com/doganersrm/subnetmaster.git
cd subnetmaster
python subnetmaster.py
```

Program önce ağı, sonra alt ağ sayısını sorar. Ardından şu komutları kullanabilirsiniz:

| Komut | İşlem |
| --- | --- |
| `detay 2` | 2 numaralı alt ağı ikilik gösterimiyle açar |
| `kaydet` | `subnet_info.txt` dosyasına yazar |
| `kaydet plan.csv` | Excel'de açılabilen tablo olarak yazar |
| `yeni` | Baştan başlar |
| `çıkış` | Kapatır |

Eski `save`, `reset` ve `exit` komutları da çalışır.

## Tek komutla

```bash
python subnetmaster.py 10.20.0.0/16 6 --kaydet plan.csv
```

<img src="docs/tek-komut.png" width="720" alt="10.20.0.0/16 ağının tek komutla 6 alt ağa bölünüp plan.csv dosyasına kaydedilmesi">

| Seçenek | İşlem |
| --- | --- |
| `-d`, `--detay NO` | Bu numaralı alt ağın ikilik ayrıntısını yazar |
| `-k`, `--kaydet DOSYA` | `.txt` veya `.csv` dosyasına yazar |

Testler: `python -m unittest`

---

Doğaner Serim
