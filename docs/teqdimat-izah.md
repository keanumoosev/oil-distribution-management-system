# Təqdimata hazırlıq: sadə izah

Bu fayl `docs/teqdimat-az.pptx` slaydlarını rahat danışmaq üçündür. Hər slaydın qeydlər (speaker notes) hissəsində də
"nə deyək" mətni var. Hər iki nəfər bütün layihəni izah edə bilməlidir, çünki sualı istənilən birinizə verə bilərlər.

## 1. Bir cümlə ilə layihə
Kuryerlərin kağız dəftərdə apardığı sifarişləri və anbar qalığını bir sistemə köçürdük: veb sayt (admin, işçi, kuryer üçün) və
Telegram bot (hesabat, xəbərdarlıq, düymələr). Hamısı bir Ubuntu maşında Docker ilə işləyir və Cloudflare ilə internetə çıxır.

## 2. Kim nəyi deyir (təklif, özünüz dəyişin)
| Slayd | Mövzu | Kim |
|---|---|---|
| 1-3 | Giriş, problem, nə düzəltdik | 1-ci natiq |
| 4 | Arxitektura | 1-ci natiq |
| 5-7 | Frontend, Backend, PostgreSQL | 2-ci natiq |
| 8-10 | Docker, Dockerfile, konteynerlər | 1-ci natiq |
| 11-12 | İnternetə çıxış (DNS), təhlükəsizlik | 2-ci natiq |
| 13-14 | Koddan sayta, sifariş axını və loglar | 1-ci natiq |
| 15 | Canlı nümayiş | Hər ikisi (biri göstərir, biri izah edir) |
| 16-17 | Çətinliklər, suallar | Hər ikisi |

## 3. Terminlər (sadə dillə)
| Termin | Sadə izah |
|---|---|
| **Frontend** | Brauzerdə görünən sayt (React ilə yazılıb). |
| **Backend** | Görünməyən hissə: qaydaları yoxlayır, bazaya yazır (FastAPI, Python). |
| **Baza (PostgreSQL)** | Bütün məlumatın (müştəri, məhsul, sifariş) saxlandığı yer. |
| **API** | Proqramların bir-biri ilə danışdığı qapı. Sayt və bot backend-lə API ilə danışır. |
| **Docker** | Proqramı lazım olan hər şeylə bir qutuya qoyur ki, hər maşında eyni işləsin. |
| **Konteyner** | O qutunun işləyən halı. |
| **Dockerfile** | Qutunun necə qurulacağını yazan resept. |
| **Docker Compose** | Bir neçə qutunu bir fayl ilə birlikdə qaldırır (`docker compose up -d`). |
| **restart: always** | Maşın söndürülüb yandırılsa və ya konteyner çöksə, özü yenidən qalxır. |
| **nginx** | Veb server: saytı göstərir və `/api` sorğularını backend-ə ötürür. |
| **Port** | Proqramın şəbəkədə qapı nömrəsi (80 sayt, 8000 backend, 5432 baza). |
| **DNS** | İnternetin telefon kitabçası: adı yazırsan, ünvanı tapır. |
| **A qeydi** | Ad → IP ünvan. Maşında port açmaq tələb edir. |
| **CNAME qeydi** | Ad → başqa ad. Bizdə `app` adı Cloudflare tunelinin adına bağlıdır. |
| **Proksi (narıncı bulud)** | Ziyarətçi Cloudflare-ə gəlir, bizim maşına yox. Əsl IP gizlənir. |
| **Tunel (Cloudflare Tunnel)** | Maşın özü Cloudflare-ə yol açır. Maşında açıq port lazım deyil. |
| **HTTPS** | Şifrələnmiş bağlantı (brauzerdə qıfıl işarəsi). Sertifikatı Cloudflare verir. |
| **.env faylı** | Şifrə, token və açarlar burada durur. Git-ə düşmür. Git-də yalnız `.env.example` var. |
| **git pull** | GitHub-dakı yeni kodu maşına çəkir. |
| **Rol** | admin hər şeyi görür; işçi anbarla işləyir; kuryer yalnız öz müştəri və sifarişlərini görür. |
| **JWT** | Giriş edəndən sonra verilən vaxtlı bilet; hər sorğu onunla gedir. |
| **Telegram bot token** | Botun şifrəsi (@BotFather verir). Heç yerdə açıq yazılmır. |

## 4. Ehtimal olunan suallar və cavablar
1. **Niyə Docker?** Hər maşında eyni işləsin, bir əmrlə qalxsın, quraşdırma səhvləri olmasın.
2. **Baza internetdən görünürmü?** Xeyr. Port yalnız maşının daxilində açılır, kənardan qoşulmaq olmur.
3. **A və CNAME fərqi?** A adı IP ünvana, CNAME adı başqa ada bağlayır. Biz tunel istifadə etdiyimiz üçün CNAME qoyduq.
4. **Niyə Cloudflare Tunnel, A qeydi yox?** A üçün maşında port açmaq və IP-ni ifşa etmək lazım olardı. Tunel daha təhlükəsizdir.
5. **HTTPS haradan gəlir?** Cloudflare sertifikat verir. SSL rejimi Full, "Always Use HTTPS" qoşuludur.
6. **Maşını yenidən yandırsaq?** Docker özü açılır və `restart: always` konteynerləri qaldırır. Təqdimatda göstərə bilərik.
7. **Şifrələr haradadır?** `.env` faylında. O, `.gitignore`-dadır, Git-ə düşmür. Repoda yalnız `.env.example` var.
8. **Bot kimə cavab verir?** Yalnız `TELEGRAM_CHAT_IDS` siyahısındakı çatlara. Başqası yazsa, cavab yoxdur.
9. **Bot xəta alsa çöküb qalırmı?** Xəta tutulur və bot işləməyə davam edir; çökərsə `restart` onu qaldırır.
10. **Bot bazaya birbaşa yazırmı?** Xeyr. Sifarişləri backend API ilə dəyişir ki, bütün qaydalar (anbar qalığı, rollar) eyni işləsin. Qalığı bazadan yalnız oxuyur.
11. **Rolları necə yoxlayırsınız?** Backend-də. Kuryer başqasının sifarişini API ilə də görə bilməz (404 alır).
12. **Anbar qalığı mənfiyə düşə bilərmi?** Xeyr. Backend və bazadakı CHECK qaydası buna icazə vermir.
13. **Test varmı?** Bəli. Backend üçün 80 avtomatik test yazılıb və keçir; bot üçün də testlər var; GitHub Actions bot testlərini işlədir.
14. **Kod maşına necə gəlir?** GitHub-dan `git pull`, sonra `docker compose up -d --build`.
15. **Niyə avtomatik deploy yoxdur?** GitHub-dan SSH ilə şəxsi noutbuka qoşulmaq mümkün olmadı (GitHub ona çata bilmir). O hissəni sildik, əl ilə `git pull` edirik.
16. **Demo hesablar (admin@company.az və s.) təhlükəli deyilmi?** İlk kodda sabit şifrələr var idi. İndi seed skripti təsadüfi şifrə yaradır və `deactivate_users.py` demo hesabları söndürür; açıq internetə çıxmazdan əvvəl bunu edirik.

## 5. Dürüst qeydlər (müəllim soruşsa)
- **Bir maşın.** Tapşırıq mətnində birinci variant üçün iki Ubuntu VM tələb olunur (biri tətbiq, biri baza). Biz təqdimatda **bir** maşınla
  göstəririk. Bunu açıq deyin. Repoda iki maşınlı quruluş da hazırdır (`deploy/vm1`, `deploy/vm2`, `docs/DEPLOYMENT.md`):
  baza ayrı maşında, yalnız tətbiq maşınından qoşulmaq olar. İstəsək ona keçmək mümkündür.
- **Tamamlanmamış hissələr.** Kuryer üçün bəzi ekranlar və çatdırılma statusları (yolda, uğursuz) hələ yoxdur. Bunu gizlətməyin.
- **Kim nə edib.** README-dəki "Team" cədvəlini doldurun: hər kəs real işini yazsın.

## 6. Təqdimat günü yoxlama siyahısı
- [ ] Maşın şarjdadır, yuxu rejimi və ekran söndürmə qapalıdır.
- [ ] `docker compose ps`: bütün konteynerlər `Up` (baza və backend `healthy`).
- [ ] Sayt domen adı ilə açılır, brauzerdə qıfıl var.
- [ ] Admin hesabı ilə giriş işləyir (parolu əzbər bilin, kağıza yazıb göstərməyin).
- [ ] Telegram botda `/start` işləyir; hər iki icazəli çat cavab alır.
- [ ] Test məlumatı hazırdır (müştəri, məhsul, anbar qalığı).
- [ ] Plan B: domen açılmasa, `http://localhost:5173` ünvanında göstərin və səbəbi dürüst deyin.
- [ ] Demo hesabları (`admin@company.az`, `samir@courier.az`) açıq internetdən əvvəl söndürülüb.
