# GuardWatch — Mevcut Sorunlar ve Engelleyiciler

**Analiz tarihi:** 2026-06-26  
**Proje durumu:** Geliştirme / Alpha

---

## Özet Tablo

| # | Sorun | Öncelik | Etki | Çözüm Zorluğu |
|---|---|---|---|---|
| 1 | Jetson agent relay'e bağlanıp düşüyor | 🔴 Yüksek | Cihaz sistemde görünmüyor | Düşük |
| 2 | Windows Firewall portları açılmadı | 🔴 Yüksek | Jetson LAN'dan ulaşamıyor | Düşük |
| 3 | Frontend absolute URL hatası | 🟡 Orta | Cross-origin cookie sorunu | Düzeltildi |
| 4 | `users.map is not a function` patlaması | 🟡 Orta | Kullanıcılar sayfası çöküyor | Düzeltildi |
| 5 | Docker hot reload çalışmıyor (Windows) | 🟡 Orta | Her değişiklik için restart lazım | Düşük |
| 6 | Orphan `agent` container relay'i çökertiyor | 🟡 Orta | Relay servis yeniden başlıyor | Düzeltildi |
| 7 | `/ws/panel` WebSocket ASGI hatası | 🟡 Orta | Dashboard WS bağlantısı kopuyor | Orta |
| 8 | Webhook endpoint 401 dönüyor | 🟡 Orta | Webhook sayfası çalışmıyor | Orta |
| 9 | Bootstrap hostname vs device_name | 🟢 Düşük | Cihaz adı yanlış kaydedilebilir | Düşük |
| 10 | save_token device_id kaydetmiyor | 🟢 Düşük | Her restart yeni bootstrap | Düşük |
| 11 | Kamera subnet taraması async gather keser | 🟢 Düşük | Tünel kopabilir | Orta |

---

## Detaylı Analiz

---

### 1. 🔴 Jetson Agent Relay'e Bağlanıp Düşüyor

**Durum:** Aktif sorun  
**Gözlem:** `journalctl -u guardwatch-agent` çıktısı defalarca "Relay bağlantısı kesildi" gösteriyor.

**Kök neden analizi:**

Birden fazla neden tespit edildi, sırasıyla:

a) **Orphan `agent` container** (birincil neden): Eski docker-compose `agent` servisi kaldırıldı ama container hâlâ ayaktaydı. Bu container relay'e bağlandı ve muhtemelen malformed JSON veya beklenmedik bir mesaj gönderdi → relay WebSocket handler'da unhandled exception → uvicorn süreci çöktü → Docker `restart: unless-stopped` ile yeniden başlattı → Jetson'ın aktif bağlantısı koptu.

b) **Relay yeniden başlamadan önceki Jetson bağlantısı:** Relay düştüğünde Jetson agent otomatik yeniden bağlanmayı dener (`backoff: 5s → 10s → 20s → ... → 60s`). Bu döngü "birkaç defa bağlanıp düşüyor" olarak görülür.

**Çözüm:**
```bash
# Orphan container'ı kaldır
docker compose down --remove-orphans

# Stack'i yeniden başlat
docker compose up -d --scale cloudflared=0

# Jetson'da servisi yeniden başlat
sudo systemctl restart guardwatch-agent
sudo journalctl -u guardwatch-agent -f
```

**Doğrulama:** Relay loglarında `"WebSocket /agent" [accepted]` görünmeli ve kapanmamalı.

---

### 2. 🔴 Windows Firewall Portları Açılmadı

**Durum:** Aktif sorun  
**Gözlem:** `New-NetFirewallRule` "Access is denied" hatası verdi — admin yetkisi olmadan çalıştırıldı.

**Etki:** Jetson (192.168.1.xxx) → PC (192.168.1.174) üzerindeki 8000 ve 8765 portları Windows Firewall tarafından bloklanabilir.

**Not:** Docker Desktop WSL2 üzerinde çalışırken bazı portlar zaten açık gelebilir (Docker kendi NAT kurallarını ekler). Ancak güvenilir değil.

**Çözüm:**
```powershell
# Yönetici olarak PowerShell aç (Başlat → sağ tık → Yönetici)
New-NetFirewallRule -DisplayName "GuardWatch-3000" -Direction Inbound -Protocol TCP -LocalPort 3000 -Action Allow
New-NetFirewallRule -DisplayName "GuardWatch-8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
New-NetFirewallRule -DisplayName "GuardWatch-8765" -Direction Inbound -Protocol TCP -LocalPort 8765 -Action Allow
```

**Doğrulama:** Jetson'dan `curl http://192.168.1.174:8000/health` → `{"status":"ok"}` dönmeli.

---

### 3. 🟡 Frontend Absolute URL Hatası → Cookie Kesilmesi (Düzeltildi)

**Durum:** Düzeltildi (2026-06-26)  
**Kök neden:** `lib/auth.ts`, `lib/api.ts`, `lib/devices.ts` dosyaları `NEXT_PUBLIC_API_URL` ortam değişkenini absolute URL olarak kullanıyordu.

```javascript
// ESKİ (hatalı)
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:3000";
fetch(`${API}/auth/me`, { credentials: "include" })
// → .env'de NEXT_PUBLIC_API_URL=http://192.168.1.174:3000
// → localhost:3000'den erişimde cross-origin istek
// → SameSite=lax cookie gönderilmez → 401 → /login redirect
// → sonsuz döngü
```

**Uygulanan çözüm:** Tüm API çağrıları relative path kullanacak şekilde güncellendi:
```javascript
// YENİ (doğru)
fetch("/auth/me", { credentials: "include" })
// Tarayıcı hangi host'tan girerse girsin, cookie daima gönderilir
```

**Etkilenen dosyalar:**
- `frontend/src/lib/auth.ts`
- `frontend/src/lib/api.ts`
- `frontend/src/lib/devices.ts`
- `frontend/src/app/dashboard/users/page.tsx`
- `frontend/src/app/dashboard/roles/page.tsx`

---

### 4. 🟡 `users.map is not a function` (Düzeltildi)

**Durum:** Düzeltildi (2026-06-26)  
**Kök neden:** Sorun 3'ün yan etkisi. `/api/users` absolute URL ile çağrıldı → 401 → `{"detail":"not authenticated"}` JSON'ı `setUsers()`'a set edildi → `users` state'i dizi değil nesne oldu → `.map()` patladı.

**React anti-pattern:** API cevabı doğrudan state setter'a set edildiğinde tip kontrolü yapılmıyor:
```javascript
fetch(...).then(r => r.json()).then(setUsers)
// r.json() bir nesne dönerse setUsers({detail: "..."}) olur
// Sonra users.map() çağrısı TypeError verir
```

**Uygulanan çözüm:** Relative path düzeltmesi ile birlikte sorun çözüldü. Ek olarak defensive guard eklenebilir:
```javascript
.then(data => setUsers(Array.isArray(data) ? data : []))
```

---

### 5. 🟡 Docker Hot Reload Windows'ta Çalışmıyor

**Durum:** Kalıcı Windows-spesifik sorun  
**Kök neden:** Docker Desktop WSL2 üzerinde çalışır. Windows NTFS dosya sistemi `inotify` events üretmez. Next.js dosya değişikliğini volume mount üzerinden algılayamaz.

**Etki:** Her `.tsx`/`.ts` değişikliğinden sonra `docker compose restart frontend` zorunlu.

**Kalıcı çözümler (öncelik sırasıyla):**

| Çözüm | Zorluk | Notlar |
|---|---|---|
| `WATCHPACK_POLLING=true` env ekle | Düşük | CPU kullanımını artırır ama çalışır |
| Dosyaları WSL2 file system'e taşı | Orta | `\\wsl$\Ubuntu\...` yolunda çalışmak |
| Docker'ı WSL2 içinden çalıştır | Orta | En iyi performans ama alışma süreci lazım |

**Geçici çözüm (şu an kullanılan):**
```bash
docker compose restart frontend
```

---

### 6. 🟡 Orphan `agent` Container Relay'i Çökertiyordu (Düzeltildi)

**Durum:** Çözüldü  
**Kök neden:** `docker-compose.yml`'den `agent` servisi kaldırıldı ancak eski container hâlâ ayaktaydı. Bu container relay'e bağlandı, muhtemelen eski token ile malformed bir mesaj gönderdi.

**Çözüm:** `docker compose down --remove-orphans` ile orphan container kaldırıldı.

---

### 7. 🟡 `/ws/panel` WebSocket ASGI Handshake Hatası

**Durum:** Aktif sorun  
**Gözlem:** Backend loglarında:
```
INFO:     connection open
INFO:     connection closed
ERROR:    ASGI callable returned without sending handshake.
```

**Kök neden:** `ws_panel.py` endpoint'i belirli koşullarda `ws.accept()` çağırmadan return ediyor olabilir. Bu genellikle şu durumlarda olur:
- Kimlik doğrulama başarısız ve handler exception yerine return yapıyor
- WebSocket upgrade isteği yetersiz header içeriyor

**Etki:** Dashboard'da `useEventStream` hook'u sürekli yeniden bağlanmaya çalışıyor, event'ler anlık gelmiyor.

**Araştırılacak:** `backend/app/routers/ws_panel.py` incelenip hangi kod yolunun accept etmeden return ettiği bulunmalı.

---

### 8. 🟡 Webhook Endpoint 401 Dönüyor

**Durum:** Aktif sorun  
**Gözlem:** Backend loglarında `GET /api/webhooks HTTP/1.1" 401 Unauthorized` tekrarlıyor.

**Kök neden:** Frontend'in webhook sayfası da absolute URL kullanıyor olabilir (sorun 3 gibi). Veya `require_auth` dependency webhook router'a doğru eklenmiş ama cookie forwarding sorunlu.

**Araştırılacak:** `frontend/src/app/dashboard` altındaki webhook sayfası varsa relative URL kullanıyor mu kontrol edilmeli.

---

### 9. 🟢 Bootstrap'ta `hostname` Kullanılıyor, `device_name` Değil

**Durum:** Düşük öncelikli tasarım sorunu  
**Kök neden:** `agent/main.py`'deki `_bootstrap_if_needed` fonksiyonu `hostname` kullanıyor:
```python
resp = await client.post(
    f"{cfg.backend_url}/api/devices/bootstrap",
    json={"name": hostname},  # ← socket.gethostname() → "jetson-orin-nano"
    ...
)
```

`--name "Test-Jetson"` parametresi `cfg.device_name`'e kaydediliyor ama bootstrap'ta kullanılmıyor.

**Etki:** Cihaz yönetim panelinde cihaz "Test-Jetson" yerine "jetson-orin-nano" gibi görünür.

**Düzeltme:**
```python
json={"name": cfg.device_name or hostname},
```

---

### 10. 🟢 `save_token` Fonksiyonu `device_id` Kaydetmiyor

**Durum:** Düşük öncelikli bug  
**Kök neden:** `agent/config.py`'deki `save_token`:
```python
def save_token(path: str, token: str) -> None:
    json.dump({"token": token}, f)  # device_id YOK!
```

Pairing ile eşleştirilen cihazlarda `device.json`'da yalnızca `{"token": "..."}` var. Bir sonraki serviste `_bootstrap_if_needed` şunu kontrol ediyor:
```python
if data.get("token") and data.get("device_id"):  # device_id yoksa False
```

Koşul False döner, tekrar bootstrap yapılmaya çalışılır (bu sefer backend yeni bir device oluşturur).

**Etki:** Pairing ile kayıt yapılan cihazlar her restart'ta yeni bir kayıt oluşturabilir.

**Düzeltme:**
```python
def save_token(path: str, token: str, device_id: str = "") -> None:
    json.dump({"token": token, "device_id": device_id}, f)
```

---

### 11. 🟢 Kamera Subnet Taraması `asyncio.gather` Ortasında Exception Fırlatabilir

**Durum:** Potansiyel sorun  
**Kök neden:** `agent/main.py`:
```python
await asyncio.gather(
    tunnel.connect(),
    start_cameras(cfg),    # ← exception fırlatırsa
    config_watcher_loop(),
)
```

Python 3.11+ `asyncio.gather()` varsayılan davranışı: herhangi bir coroutine exception fırlatırsa diğerleri **cancel** edilir. Eğer `scan_rtsp_subnet` içinde unhandled exception olursa `tunnel.connect()` iptal edilebilir.

**Mevcut durum:** `discover_all` içindeki `scan_rtsp_subnet` `return_exceptions=True` kullanıyor, bu yüzden muhtemelen güvenli. Ama `start_cameras` fonksiyonunun kendisi try/except ile sarılmamış.

**Düzeltme:**
```python
async def start_cameras(cfg):
    try:
        ...
    except Exception as exc:
        logger.error("Kamera başlatma hatası: %s", exc)
```

---

## Öncelikli Eylem Listesi

```
Şimdi yapılacaklar (sistem çalışsın diye):
  1. Yönetici PowerShell → 3 firewall kuralı ekle
  2. docker compose down --remove-orphans && docker compose up -d
  3. Jetson → sudo systemctl restart guardwatch-agent

Kısa vadede yapılacaklar (bu hafta):
  4. bootstrap'ta cfg.device_name kullan (sorun 9)
  5. save_token'e device_id ekle (sorun 10)
  6. start_cameras'a try/except ekle (sorun 11)
  7. ws_panel.py incelenip ASGI handshake hatası düzeltilsin (sorun 7)

Orta vadede yapılacaklar:
  8. Frontend'e WATCHPACK_POLLING=true ekle (sorun 5)
  9. Webhook sayfası relative URL kullanıyor mu kontrol et (sorun 8)
```
