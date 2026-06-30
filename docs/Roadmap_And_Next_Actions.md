# GuardWatch — Yol Haritası ve Sonraki Adımlar

**Güncelleme tarihi:** 2026-06-26  
**Mevcut aşama:** Faz 0 — Yerel Test

---

## Genel Vizyon

GuardWatch'ın hedefi: Türkiye genelindeki güvenlik kulübelerinde görev yapan personelin uykuya dalmasını, hareketsiz kalmasını veya dikkatini kaybetmesini otomatik olarak tespit eden, merkezi yönetimli, düşük maliyetli bir yapay zeka sistemi kurmak.

---

## Faz Haritası

```
Faz 0 │ Yerel Test          │ ▓▓▓▓▓░░░░░ %50  │ Şimdi
Faz 1 │ Pilot Dağıtım       │ ░░░░░░░░░░ %0   │ ~2 hafta
Faz 2 │ Çok Kulübe          │ ░░░░░░░░░░ %0   │ ~1 ay
Faz 3 │ Üretim Hazırlığı    │ ░░░░░░░░░░ %0   │ ~2 ay
Faz 4 │ Ölçekleme           │ ░░░░░░░░░░ %0   │ ~3 ay+
```

---

## Faz 0 — Yerel Test Ortamı

**Amaç:** Sistemi tek bir PC + tek bir Jetson ile eksiksiz çalıştırmak. Tarayıcıdan Jetson terminaline bağlanabilmek, ihlalleri görebilmek.

**Süre tahmini:** 1-2 gün

### Milestone 0.1 — Altyapı Hazırlığı ✅

| Görev | Durum |
|---|---|
| docker-compose stack hazır (postgres, backend, relay, frontend) | ✅ |
| .env dosyası LAN IP ile güncellendi | ✅ |
| Demo device seed kaldırıldı | ✅ |
| Bootstrap endpoint backend'de aktif | ✅ |
| Frontend auth cookie döngüsü düzeltildi | ✅ |
| `users.map` crash düzeltildi | ✅ |
| Orphan agent container kaldırıldı | ✅ |

### Milestone 0.2 — Jetson Bağlantısı 🔄

| Görev | Durum | Eylem |
|---|---|---|
| Yönetici PowerShell → firewall kuralları | ❌ | **Sen yap** |
| Jetson'da bootstrap çalıştır | ❌ | **Sen yap** |
| Jetson panelde görünüyor | ❌ | Otomatik (bootstrap sonrası) |
| Tarayıcı terminali çalışıyor | ❌ | Test et |
| Canlı akış görüntüleniyor | ❌ | Kamera bağlıysa test et |

### Milestone 0.3 — İhlal Akışı Testi

| Görev | Durum | Eylem |
|---|---|---|
| `DevToolbar` ile simüle edilmiş event gönder | ❌ | Dashboard → Dev araçları |
| Toast bildirimi görünüyor | ❌ | Test |
| Event geçmişte listeleniyor | ❌ | Test |
| Ses bildirimi çalışıyor | ❌ | Test |

**KPI'lar:** Jetson panelde yeşil görünüyor, terminal açılıyor, simüle event toast gösteriyor.

---

## Faz 1 — Pilot Dağıtım (Tek Gerçek Kulübe)

**Amaç:** Gerçek bir güvenlik kulübesine, gerçek kamera ile sistem kurulumu. Cloudflare Tunnel ile internet üzerinden erişim.

**Süre tahmini:** 1-2 hafta

### Milestone 1.1 — Domain ve HTTPS

| Görev | Öncelik | Notlar |
|---|---|---|
| Domain satın al (örn. guardwatch.com.tr) | Yüksek | Cloudflare DNS önerilir |
| Cloudflare Tunnel token al | Yüksek | `cloudflared tunnel login` |
| `.env`'e `CLOUDFLARE_TUNNEL_TOKEN` ekle | Yüksek | |
| `COOKIE_SECURE=true` yap | Yüksek | HTTPS aktifken |
| JWT_SECRET güçlü rastgele değer yap | Yüksek | `openssl rand -hex 32` |
| BOOTSTRAP_SECRET değiştir | Yüksek | Güvenli rastgele değer |
| `CORS_ORIGINS` domain ile güncelle | Orta | |

### Milestone 1.2 — Kamera Entegrasyonu

| Görev | Öncelik | Notlar |
|---|---|---|
| Kamera IP'sini öğren (router DHCP tablosu) | Yüksek | |
| `bootstrap.sh --cameras "rtsp://IP:554/stream"` ekle | Yüksek | |
| RTSP akışının Jetson'a ulaştığını doğrula | Yüksek | `vlc rtsp://...` ile test |
| YOLO pipeline'ın çalıştığını doğrula | Yüksek | `journalctl -u guardwatch-agent` |
| İlk gerçek ihlal kaydı | Orta | Kameraya bak, uyku taklit et |

### Milestone 1.3 — Headless Kurulum (SD Kart)

| Görev | Öncelik | Notlar |
|---|---|---|
| `cloud-init/user-data` dosyasını doldur | Orta | Şifre, hostname |
| `cloud-init/network-config` WiFi'yi doldur (varsa) | Orta | |
| SD karta kopyala ve Jetson'a tak | Orta | Ekransız boot |
| SSH ile erişim doğrula | Orta | `ssh jetson@IP` |
| Website'den Jetson'ın göründüğünü doğrula | Yüksek | |

**KPI'lar:** İnternet üzerinden `https://domain.com/dashboard`'a girilip gerçek kulübeden gelen ihlal görülüyor.

**Riskler:**
- Kamera RTSP formatı desteklenmeyebilir → alternatif RTSP path dene
- Cloudflare WebSocket limitleri (ücretsiz planda 30 dakika timeout) → keepalive ekle

---

## Faz 2 — Çok Kulübe Yönetimi

**Amaç:** 5-20 kulübeyi aynı anda yönetmek. Grup yönetimi, lokasyon bazlı filtreleme, çok kullanıcı.

**Süre tahmini:** 3-4 hafta

### Milestone 2.1 — Kullanıcı ve Rol Yönetimi

| Görev | Öncelik |
|---|---|
| Operatör rolü oluştur (sadece events okuyabilir) | Yüksek |
| Yönetici rolü oluştur (cihaz yönetimi dahil) | Yüksek |
| Her kulübe için ayrı operatör hesabı | Orta |
| RBAC izin matrisini test et | Yüksek |

### Milestone 2.2 — Lokasyon Bazlı Gruplama

| Görev | Öncelik |
|---|---|
| İl/ilçe/mahalle verisi yükle (API veya statik CSV) | Orta |
| Kamera gruplarını lokasyona ata | Orta |
| Dashboard'da il/ilçe filtreleme ekle | Orta |
| "Bölge Yöneticisi" rolü: sadece kendi grubunu görsün | Orta |

### Milestone 2.3 — Fleet Yönetimi

| Görev | Öncelik |
|---|---|
| Cihaz listesinde toplu durum görünümü | Yüksek |
| Offline cihaz bildirimi (email/webhook) | Orta |
| Jetson uzaktan güncelleme mekanizması | Düşük |
| Cihaz son görülme tarihi filtresi | Orta |

### Milestone 2.4 — Bildirim Sistemi

| Görev | Öncelik |
|---|---|
| Webhook konfigürasyonu (Slack, Teams, özel) | Orta |
| Email bildirimleri | Düşük |
| İhlal başına gecikme analizi (ne kadar sürede tespit edildi) | Düşük |

**KPI'lar:** 10 cihaz aynı anda online, her birinden event geliyor. Bölge yöneticisi sadece kendi grubunu görüyor.

**Riskler:**
- Relay tek point of failure: relay düşerse tüm cihazlar disconnected → Faz 3'te çözülecek
- PostgreSQL bağlantı limiti: 20+ cihaz + aktif tarayıcılar → connection pooling ekle

---

## Faz 3 — Üretim Hazırlığı

**Amaç:** Sistemi 7/24 güvenilir şekilde çalıştırmak. Veri güvenliği, izleme, yedekleme.

**Süre tahmini:** 3-4 hafta

### Milestone 3.1 — Güvenlik Sertleştirmesi

| Görev | Öncelik |
|---|---|
| Tüm secret'lar Docker secrets veya Vault'a taşı | Yüksek |
| Rate limiting (login, bootstrap endpoint) | Yüksek |
| PostgreSQL dışarıya kapalı (5432 expose kaldır) | Yüksek |
| BOOTSTRAP_SECRET rotasyon mekanizması | Orta |
| JWT refresh token güvenli saklama | Orta |
| Audit log (kim ne zaman ne yaptı) | Orta |

### Milestone 3.2 — İzleme ve Alerting

| Görev | Öncelik |
|---|---|
| Prometheus metrics endpoint ekle (FastAPI) | Orta |
| Grafana dashboard kur | Orta |
| Uptime monitoring (relay, backend, frontend) | Yüksek |
| PostgreSQL backup cron job | Yüksek |
| Log aggregation (Loki veya Papertrail) | Düşük |

### Milestone 3.3 — Altyapı Güçlendirme

| Görev | Öncelik |
|---|---|
| VPS'e taşı (Hetzner, DigitalOcean, OVH) | Yüksek |
| Docker Compose → Coolify veya Dokku | Orta |
| PostgreSQL günlük yedekleme (S3/Backblaze) | Yüksek |
| SSL sertifika otomasyonu (Let's Encrypt) | Yüksek |
| Relay yatay ölçekleme planı | Düşük |

**KPI'lar:** 30 günlük uptime %99.5+, her gece otomatik DB yedek, alarm e-postası çalışıyor.

---

## Faz 4 — Ölçekleme ve Ürün Olgunluğu

**Amaç:** 100+ cihaz, çok müşteri (SaaS), gelişmiş AI.

**Süre tahmini:** 2-3 ay

### Milestone 4.1 — DeepStream Pipeline

| Görev | Öncelik |
|---|---|
| Jetson DeepStream SDK entegrasyonu | Yüksek |
| GPU hızlandırmalı çoklu kamera analizi | Yüksek |
| FPS optimizasyonu (720p → 480p analiz) | Orta |
| Özel model eğitimi (güvenlik görevlisi pozu) | Orta |

### Milestone 4.2 — Çok Kiracı (Multi-Tenant)

| Görev | Öncelik |
|---|---|
| Organization / tenant kavramı ekle | Yüksek |
| Her müşteri kendi cihazlarını görür | Yüksek |
| White-label özelleştirme (logo, renk) | Düşük |
| Faturalama entegrasyonu (Stripe) | Düşük |

### Milestone 4.3 — Mobil Uygulama

| Görev | Öncelik |
|---|---|
| React Native veya Flutter app | Orta |
| Push notification (FCM) | Orta |
| Canlı görüntü mobilde | Düşük |

**KPI'lar:** 100 cihaz eş zamanlı online, relay CPU %40 altında, ortalama ihlal bildirim gecikmesi < 3 saniye.

---

## Teknik Borç ve Temizlik Listesi

Bunlar özellik değil, mevcut kodun iyileştirilmesi gereken kısımları:

| # | Borç | Etki | Faz |
|---|---|---|---|
| 1 | `save_token` device_id kaydetmiyor | Pairing cihazlar yeniden bootstrap yapıyor | 0/1 |
| 2 | bootstrap'ta hostname değil cfg.device_name kullan | Yanlış cihaz adı kaydı | 0/1 |
| 3 | `start_cameras` try/except ile sarılmamış | Tünel kopabilir | 1 |
| 4 | `ws_panel.py` ASGI handshake hatası | Dashboard WS güvensiz | 1 |
| 5 | Frontend WATCHPACK_POLLING=true | Geliştirme verimliliği | 1 |
| 6 | `useCurrentUser` hook 401'de redirect yapmıyor sadece null dönüyor | Admin menüsü belirsiz görünüyor | 2 |
| 7 | Connection pool yok (SQLAlchemy default) | 20+ eş zamanlı istek sorun çıkarabilir | 2 |
| 8 | Relay'de rate limiting yok | DDoS/spam bağlantı açığı | 3 |

---

## Başarı Metrikleri (KPI Özeti)

| Metrik | Faz 0 hedefi | Faz 1 hedefi | Faz 2 hedefi |
|---|---|---|---|
| Aktif cihaz sayısı | 1 | 1 (gerçek) | 5-20 |
| İhlal bildirimi gecikmesi | < 10 sn | < 5 sn | < 3 sn |
| Dashboard uptime | — | %95 | %99 |
| Canlı terminal gecikmesi | < 1 sn | < 1 sn | < 1 sn |
| Onboarding süresi (yeni Jetson) | 10 dk | 5 dk | 2 dk |
| Yanlış pozitif oranı | — | < %20 | < %10 |

---

## Hemen Yapılması Gerekenler (Bu Hafta)

```
BUGÜN:
  □ Yönetici PowerShell → 3 firewall kuralı ekle (sorun #2)
  □ docker compose down --remove-orphans && docker compose up -d
  □ Jetson → sudo systemctl restart guardwatch-agent
  □ Jetson panelde görünüyor mu doğrula

BU HAFTA:
  □ agent/main.py → bootstrap'ta cfg.device_name kullan
  □ agent/config.py → save_token'e device_id ekle
  □ agent/main.py → start_cameras'a try/except ekle
  □ backend/app/routers/ws_panel.py → ASGI handshake hatası araştır
  □ Tarayıcı terminalini test et (Jetson'a hostname komutu gönder)
  □ Simüle event ile ihlal akışını test et
```
