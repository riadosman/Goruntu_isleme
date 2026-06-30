# GuardWatch — Proje Mimarisi ve İş Akışı

---

## 1. Basit Anlatım (Başlangıç Seviyesi)

GuardWatch, güvenlik kulübelerindeki görevlilerin uykuya dalıp dalmadığını, gözlerini kapatıp kapatmadığını veya hareketsiz kalıp kalmadığını otomatik olarak tespit eden bir sistemdir.

**Nasıl çalışır — 5 adımda:**

1. Bir Jetson cihazı (küçük bir bilgisayar) güvenlik kulübesine yerleştirilir ve kameraya bağlanır.
2. Jetson, kameradan canlı görüntü alır ve bunu yapay zeka ile analiz eder.
3. İhlal tespit edildiğinde (uyku, hareketsizlik vb.) bir alarm kaydı ve ekran görüntüsü merkezi sunucuya gönderilir.
4. Güvenlik yöneticisi web tarayıcısından canlı paneli açar ve anlık olarak tüm ihlalleri görür.
5. Yönetici istediğinde tarayıcı üzerinden Jetson'ın terminaline bağlanabilir — ekran/klavye gerektirmez.

---

## 2. Teknik Anlatım (Uygulama Seviyesi)

Sistem 5 ana bileşenden oluşur: **Jetson Agent**, **Relay Server**, **Backend API**, **PostgreSQL**, **Next.js Frontend**.

```
[Kamera RTSP] ──► [Jetson Agent] ──WS──► [Relay Server] ──HTTP──► [Backend API] ──► [PostgreSQL]
                        │                       │                        │
                        │                       └──WS──► [Browser]       └── REST API
                        └── /api/devices/bootstrap ──────────────────────────────────►
```

---

## 3. Sistem Mimarisi

### Bileşenler ve Rolleri

| Bileşen | Teknoloji | Port | Rol |
|---|---|---|---|
| **Frontend** | Next.js 14 | 3000 | Web arayüzü, kullanıcı paneli |
| **Backend API** | FastAPI (Python 3.11) | 8000 | İş mantığı, kimlik doğrulama, veri yönetimi |
| **Relay Server** | FastAPI + WebSocket | 8765 | Jetson ↔ Tarayıcı köprüsü |
| **Veritabanı** | PostgreSQL 16 | 5432 | Kalıcı veri depolama |
| **Jetson Agent** | Python 3 | — | Kamera analizi, sunucuya bağlantı |

### Docker Compose Ağ Topolojisi

```
┌─────────────────────────────────────────────────────────┐
│  Docker Network (guardwatch_website_default)             │
│                                                          │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐            │
│  │ postgres │   │ backend  │   │  relay   │            │
│  │  :5432   │◄──│  :8000   │◄──│  :8765   │            │
│  └──────────┘   └──────────┘   └──────────┘            │
│                      ▲               ▲                  │
│                 ┌────┴────┐          │                  │
│                 │frontend │          │                  │
│                 │  :3000  │          │                  │
│                 └─────────┘          │                  │
└──────────────────────────────────────┼──────────────────┘
                                       │ (dışarıdan erişim)
                              ┌────────┴────────┐
                              │  Jetson Agent   │
                              │  (LAN / WAN)    │
                              └─────────────────┘
```

---

## 4. Adım Adım İş Akışı

### 4.1 Cihaz Kaydı (Zero-Touch Bootstrap)

```
Jetson                         Backend
  │                               │
  │── POST /api/devices/bootstrap ►│
  │   Authorization: Bearer SECRET │
  │   body: {"name": "Kule-1"}     │
  │                               │
  │◄── 201 {device_id, token} ────│
  │                               │
  │ → device.json'a kaydet        │ → devices tablosuna INSERT
```

1. Jetson açılınca `bootstrap.sh` çalışır.
2. Backend'e `BOOTSTRAP_SECRET` ile kayıt isteği gönderilir.
3. Backend `device_id` ve `token` üretir, veritabanına kaydeder.
4. Token Jetson'ın `/etc/guardwatch/device.json` dosyasına kaydedilir.
5. **Bir daha pairing kodu girmek gerekmez.**

### 4.2 Relay Bağlantısı

```
Jetson Agent                   Relay Server
     │                              │
     │── WS connect ───────────────►│
     │── {"type":"hello",           │
     │    "device_id":"...",        │
     │    "token":"..."} ──────────►│
     │                              │── manager.register(device_id, ws)
     │◄── {"type":"code",           │
     │     "code":"A1B2C3"} ────────│   (pairing modu için; bootstrap'ta gerekli değil)
     │                              │
     │         [bağlı kalır]        │
     │── {"type":"heartbeat"} ──────►│── POST /relay/notify (backend'e bildir)
```

### 4.3 İhlal Tespiti ve Olayın Akışı

```
Kamera ──RTSP──► Jetson (YOLO/MediaPipe)
                    │ İhlal tespit edildi
                    │── WS ch1 ──► Relay ──► POST /relay/notify
                                                │
                                          Backend:
                                          ├── events tablosuna INSERT
                                          ├── screenshot kaydedildi
                                          └── WS /ws/panel üzerinden
                                              tarayıcıya push

Tarayıcı ──WS /ws/panel──► Frontend hook (useEventStream)
             │ event_created mesajı
             ├── events listesine ekle
             ├── toast bildirimi göster
             └── ses çal (etkinse)
```

### 4.4 Canlı Terminal (Browser → Jetson)

```
Tarayıcı                    Relay                   Jetson
   │── WS /terminal/{id} ──►│                          │
   │                        │── {"type":"term_open"} ──►│
   │                        │                          │ bash açar
   │── komut yazılır ───────►│── {"type":"term_input"} ►│── bash'e gönder
   │◄── çıktı ──────────────│◄── {"type":"term_out"} ──│
```

### 4.5 Canlı Kamera Akışı (Browser → Relay → Jetson)

```
Tarayıcı                     Relay                    Jetson
   │── WS /stream/{id}/{cam}──►│                          │
   │                           │── {"type":"stream_start"}►│
   │                           │                          │ RTSP → JPEG frame'ler
   │◄── binary frame ──────────│◄── ch3 binary frames ───│
   │   (canvas'a çiz)          │                          │
```

---

## 5. Teknoloji Yığını ve Gerekçeler

### Frontend: Next.js 14

| Özellik | Neden kullanıldı |
|---|---|
| **App Router** | Sunucu tarafı render + client component karışımı |
| **`"use client"` bileşenleri** | WebSocket hook'ları tarayıcıda çalışmalı |
| **Rewrites (next.config.mjs)** | `/auth/*`, `/api/*` → backend proxy (CORS sorununu çözer) |
| **Middleware (JWT verify)** | Sunucu tarafında cookie doğrulama, redirect loop olmadan |
| **Tailwind CSS** | Hızlı stil geliştirme, dark mode desteği |
| **Alternatif:** React + Vite | Daha basit ama SSR yoktur, SEO zayıf |

### Backend: FastAPI (Python 3.11)

| Özellik | Neden kullanıldı |
|---|---|
| **FastAPI** | Otomatik OpenAPI dokümantasyonu, async desteği, tip güvenliği |
| **SQLAlchemy + Alembic** | ORM + veritabanı migration yönetimi |
| **python-jose** | JWT token imzalama/doğrulama |
| **httpx** | Async HTTP client (relay → backend, backend → relay) |
| **Pydantic v2** | Request/response şema doğrulama |
| **Alternatif:** Django REST | Çok daha ağır, async desteği zayıf |
| **Alternatif:** Express.js | JavaScript tutarlılığı ama Python AI ekosistemine uzak |

### Relay: FastAPI WebSocket Server

Ayrı bir servis olarak relay'in bulunmasının nedeni:

- **Jetson uzun süreli bağlantı** gerektirir (WebSocket persistent)
- **Backend HTTP tabanlı** kalabilir (stateless)
- **Bağımsız ölçeklenme:** relay düşerse backend etkilenmez
- Relay, hem Jetson Agent'ı hem de tarayıcı terminalini/stream'ini yönetir

### Veritabanı: PostgreSQL 16

| Tablo | İçerik |
|---|---|
| `devices` | Kayıtlı Jetson cihazları, token hash, online durumu |
| `events` | İhlal kayıtları (tip, zaman, ekran görüntüsü yolu) |
| `users` | Sistem kullanıcıları |
| `roles` | RBAC rolleri |
| `role_permissions` | Servis bazlı okuma/yazma/silme hakları |
| `camera_groups` | Kamera grupları (il/ilçe/mahalle ile ilişkili) |
| `cameras` | Kayıtlı kameralar ve RTSP URL'leri |
| `iller / ilceler / mahalleler` | Türkiye idari sınır verileri |

### Jetson Agent: Python 3

| Modül | Görev |
|---|---|
| `main.py` | Ana döngü, bootstrap, asyncio.gather orkestrasyonu |
| `tunnel.py` | Relay WebSocket bağlantısı, otomatik yeniden bağlanma |
| `cam_discovery.py` | RTSP kamera taraması, USB kamera keşfi |
| `pipeline_mgr.py` | YOLO/MediaPipe pipeline yönetimi |
| `stream.py` | RTSP → JPEG frame → relay ch3 gönderimi |
| `term_relay.py` | Bash process yönetimi, terminal I/O |
| `config.py` | `/etc/guardwatch/agent.conf` okuma |

---

## 6. Kimlik Doğrulama Katmanları

| Katman | Yöntem | Kullanılan yer |
|---|---|---|
| **Web kullanıcıları** | JWT cookie (HttpOnly, SameSite=lax) | `/auth/login` → `/auth/me` |
| **Jetson cihazları** | Bearer token (SHA256 hash'li, DB'de) | `/api/devices/{id}/cameras` |
| **Zero-touch kayıt** | BOOTSTRAP_SECRET | `/api/devices/bootstrap` |
| **Relay ↔ Backend** | X-Relay-Key header | `/relay/notify`, `/relay/register` |
| **Agent ↔ Relay** | AGENT_SECRET (opsiyonel) | WS hello mesajı |

---

## 7. Veri Akışı — Tam Sistem Yürütme Akışı

```
[1] Jetson açılır
     └── bootstrap.sh çalışır
          ├── Python ortamı kurulur
          ├── agent.conf oluşturulur
          └── guardwatch-agent servisi başlar

[2] Agent başlar
     ├── /etc/guardwatch/device.json varsa: token yükle
     └── yoksa: POST /api/devices/bootstrap → token al, kaydet

[3] Paralel async görevler başlar (asyncio.gather)
     ├── tunnel.connect() → ws://relay:8765/agent
     │    └── hello gönder → code al (veya zaten paired)
     ├── start_cameras() → RTSP tarama veya URL'den yükle
     │    ├── pipeline_mgr.start(rtsp_url) → YOLO başlar
     │    └── POST /api/devices/{id}/cameras → kamera kaydet
     └── config_watcher_loop() → 30sn'de bir agent.conf kontrol

[4] YOLO ihlal tespit eder
     ├── Ekran görüntüsü JPEG alınır
     └── ch1 WS mesajı → Relay → POST /relay/notify → Backend
          ├── events tablosuna INSERT
          ├── screenshot /uploads/... yoluna kaydedilir
          └── /ws/panel WebSocket → tüm açık tarayıcılara push

[5] Tarayıcıda panel
     ├── useEventStream() → event_created → events listesine ekle
     ├── Toast bildirim gösterilir
     └── Yönetici "Terminal" butonuna tıklar
          └── ws://relay:8765/terminal/{device_id}
               ├── Relay → term_open → Jetson'da bash açılır
               └── Yönetici komut yazar → bash cevap verir
```

---

## 8. Alternatif Teknoloji Karşılaştırması

| Bileşen | Kullanılan | Alternatif 1 | Alternatif 2 |
|---|---|---|---|
| Frontend | Next.js 14 | React + Vite | Vue 3 + Nuxt |
| Backend | FastAPI | Django REST | Express.js |
| DB | PostgreSQL | SQLite | MongoDB |
| Relay | FastAPI WS | Socket.IO | NATS |
| Agent dil | Python | Rust | Go |
| AI pipeline | YOLO + MediaPipe | OpenCV (klasik) | DeepStream |
| Auth | JWT cookie | Session cookie | OAuth2 |
| Kapsayıcı | Docker Compose | Kubernetes | Bare metal |

**Neden bu yığın seçildi:** Python ekosistemine yakınlık (AI/ML kütüphaneleri), hızlı prototipleme, Jetson'da iyi destek (Python resmi SDK'ları NVIDIA tarafından sağlanır).
