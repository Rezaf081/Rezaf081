# سامانه مدیریت دفتر بیمه

MVP فارسی و راست‌چین برای یک دفتر بیمه و چند کاربر؛ Django Modular Monolith، SQLite WAL، Django Templates و جاوااسکریپت سبک، جریان SSE روی جدول پایدار، چاپ HTML و خروجی XLSX. مبلغ‌ها در پایگاه داده به ریال صحیح ذخیره و در رابط به ریال وارد/نمایش می‌شوند. منطقه زمانی برنامه `Asia/Tehran` است.

> این مخزن در وضعیت توسعه و آزمون است، نه تأییدشده برای اطلاعات واقعی مشتری یا production. به‌ویژه مقصد بکاپ off-site و بازیابی کنترل‌شده از UI هنوز کامل نیست؛ پیش از استفاده واقعی، بخش «محدودیت‌های جاری» را بخوانید.

## نیازمندی محلی

- Python 3.11+ (پیشنهاد: 3.12) و pip
- نصب بسته‌ها: `pip install -r requirements.txt`

## راه‌اندازی توسعه

```bash
cd insurance-office
cp .env.example .env
# در .env مقدار DJANGO_SECRET_KEY را با یک مقدار تصادفی جایگزین کنید.
# برای اجرای محلی، SQLITE_PATH باید ./db.sqlite3 باشد (نه /data/db.sqlite3؛ مسیر /data فقط داخل Compose است).
python manage.py migrate
python manage.py seed_initial
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:8000
```

ورود پنل: `/login/`؛ پنل مدیریت Django: `/admin/`. Seed فقط نقش‌ها، شش گروه/۲۴ نوع بیمه، شرکت فعال «بیمه ایران»، و تنظیمات دفتر را ایجاد می‌کند؛ شرکت‌های دیگر غیرفعال می‌شوند تا در فرم ثبت جدید نمایش داده نشوند، اما داده‌های تاریخی حذف نمی‌شوند. نام پیش‌فرض دفتر «نمایندگی بیمه ایران — آقای حسینی» است و اگر نام قبلاً سفارشی شده باشد seed آن را بازنویسی نمی‌کند. کاربر یا مشتری آزمایشی نمی‌سازد. حساب مدیر اولیه را با `createsuperuser` بسازید؛ برای ساخت حساب‌های روزمره از داخل پنل، به «تنظیمات ← کاربران و سطح دسترسی» بروید و نقش مدیر دفتر، کارمند یا مشاهده‌گر را انتخاب کنید.

تست‌ها:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

## استقرار Docker (طرح پایه)

قبل از راه‌اندازی:

1. `.env.example` را به `.env` کپی کنید؛ secret، دامنه، CSRF trusted origins و مقادیر production را تعیین کنید. فایل `.env` را commit نکنید.
2. یک کلید Fernet بسازید و خارج از مخزن و خارج از volume پایگاه داده/بکاپ نگه دارید:
   ```bash
   python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())' > /root/insurance-backup.key
   chmod 600 /root/insurance-backup.key
   export BACKUP_KEY_FILE_HOST=/root/insurance-backup.key
   ```
   نگهداری کلید کنار فایل‌های بکاپ، حتی در volume جدا، ریسک بازیابی پس از نفوذ را افزایش می‌دهد.
3. گواهی TLS را در `deploy/certs/fullchain.pem` و `deploy/certs/privkey.pem` نصب کنید. گواهی/تمدید آن در Compose نمونه خودکار provision نمی‌شود.
4. در `.env`، `DJANGO_ALLOWED_HOSTS` و `DJANGO_CSRF_TRUSTED_ORIGINS` را برای دامنه واقعی تنظیم کنید؛ `DJANGO_DEBUG=false` و Cookie امن را حفظ کنید.
5. سرویس را build کنید، سپس migration و seed را به‌صورت کنترل‌شده و فقط یک‌بار اجرا کنید:
   ```bash
   docker compose build
   docker compose run --rm web python manage.py migrate
   docker compose run --rm web python manage.py seed_initial
   docker compose run --rm web python manage.py createsuperuser
   docker compose run --rm web python manage.py collectstatic --noinput
   docker compose up -d
   ```

`compose.yml` سه سرویس web، backup-worker و Nginx و volumeهای پایدار SQLite/backup/static را تعریف می‌کند. SQLite باید روی دیسک محلی همان میزبان باشد؛ volume شبکه‌ای/NFS و چند میزبان/چند replica پشتیبانی نمی‌شود. Nginx برای `/app/events/` buffering را خاموش می‌کند. TLS termination در Nginx است؛ `X-Forwarded-Proto` به Django می‌رسد. برای به‌روزرسانی، ابتدا بکاپ را بررسی کنید، سپس migration کنترل‌شده را اجرا کنید؛ migration همزمان در چند process اجرا نکنید.

### بازیابی ایمن (روش فعلی CLI)

بازیابی زنده از درخواست وب در این نسخه عمداً غیرفعال است؛ جایگزینی فایل SQLite در حالی که processهای وب/worker متصل‌اند ایمن نیست. برای بازیابی آزمایشی، ابتدا نسخه پشتیبان را روی محیط جداگانه امتحان کنید. در سرور اصلی، پنجره نگهداری اعلام کنید، سرویس‌های web و backup-worker را متوقف کنید، job ID را از تاریخچه بردارید و فرمان را در کانتینر یک‌بارمصرف اجرا کنید:

```bash
docker compose stop web backup-worker
docker compose run --rm web python manage.py restore_backup <job_id>
docker compose up -d
```

فرمان ابتدا بکاپ را بررسی و بکاپ اضطراری می‌گیرد. پس از Restore، سلامت/ورود و داده‌ها را دستی کنترل کنید. این فرایند هنوز orchestration خودکار، maintenance gate برای همه درخواست‌ها و آزمون بازیابی جداگانه ندارد؛ تا تکمیل آن، بازیابی را فقط اپراتور فنی مجاز انجام دهد.

## فایل‌ها و داده‌ها

- پایگاه داده محلی توسعه: `db.sqlite3` (در git نادیده گرفته شده)
- بکاپ محلی پیش‌فرض توسعه: `backups_data/`؛ هرگز مسیر عمومی وب نباشد
- Docker data volumeها: `database`, `backups`, `staticfiles`
- کلید بکاپ باید خارج از دیتابیس و آرشیو بکاپ باشد. گم‌شدن کلید یعنی بازیابی نسخه رمز‌شده ناممکن است.
- برای انتقال واقعی به خارج سرور، object storage خصوصی و پیاده‌سازی/آزمون upload و verify لازم است؛ در نسخه فعلی `BACKUP_REMOTE_ENABLED` صرفاً وضعیت مقصد را نشان می‌دهد و انتقال S3/offsite پیاده‌سازی نشده است.

## قابلیت‌های موجود در کد

- Custom User، گروه‌ها/Permissions و ورود داخلی بدون ثبت‌نام عمومی؛ مدل مشتری با کد ملی یکتا؛ شش گروه و ۲۴ نوع اولیه؛ انواع/شرکت‌ها قابل مدیریت.
- ثبت بیمه تراکنشی با idempotency، رسید snapshot، اقساط/چک/ضمانت پویا؛ پرداخت و برگشت؛ رویدادهای تغییر وضعیت؛ محاسبه معوق بر اساس مانده و تاریخ تهران.
- پرونده مشتری، داشبورد، گزارش‌ها، HTML print A4/A5، XLSX، audit log، SSE، پشتیبان‌گیری SQLite online API + gzip/Fernet + SHA-256 و worker زمان‌بندی محلی.
- تقویم شمسی سمت مرورگر بر مبنای `Intl` Persian calendar؛ اعتبارسنجی نهایی تاریخ در سرور.

## توکن CSRF توسعه

در حالت توسعه (`DEBUG=True`) مسیر `/dev/csrf/` یک JSON شامل توکن و cookie همان مرورگر می‌دهد تا عیب‌یابی ساده باشد. این مسیر در production با `DEBUG=False` پاسخ 404 می‌دهد. توکن را از همین مرورگری که درخواست POST می‌فرستد بگیرید؛ توکن را میان نشست‌ها کپی نکنید.

## محدودیت‌ها و ریسک‌های شناخته‌شده

- تست‌های فعلی Django فقط منطق/درخواست‌های منتخب را پوشش می‌دهند؛ Playwright/browser test، جریان کامل دو مرورگر و تست واقعی رقابت نویسنده‌ها با processهای مستقل روی فایل SQLite هنوز اجرا/تکمیل نشده است.
- Restore از UI مسدود است و بازیابی فقط با CLI و توقف دستی سرویس‌ها انجام می‌شود؛ این مسیر نیز روی محیط جداگانه به‌صورت end-to-end آزمون نشده است.
- ذخیره خارج از سرور، S3، retry/backoff کامل، lock مشترک job، قفل جلوگیری از دوبارکاری worker و retention مقصد خارجی پیاده‌سازی نشده‌اند. بکاپ محلی به‌تنهایی در برابر خرابی/از دست رفتن سرور کافی نیست.
- فیلدهای داده‌محور اختصاصی هر نوع بیمه و مدیریت/اعتبارسنجی allowlist نسخه schema در فرم‌ها کامل نشده‌اند. محدودسازی نرخ ورود، گردش رسمی ایجاد/ابطال ثبت با تعهد باز، اصلاح هویت مشتری با تاریخچه، جایگزینی کنترل‌شده چک، و برخی گزارش‌های موعد نزدیک/سررسید امروز نیز باید پیش از بهره‌برداری تکمیل شوند.
- اتصال‌های HTMX/Alpine.js از CDN یا بسته محلی در این اسکلت نیامده‌اند؛ تعاملات موجود با JavaScript مستقیم پیاده شده‌اند. برای این پیش‌نمایش از منابع خارجی استفاده نمی‌شود.
- هنوز مرورگر واقعی، HTTPS روی دامنه، Docker Compose، مانیتورینگ دیسک/قفل SQLite و بار SSE در این محیط اجرا نشده‌اند.

## نکات امنیتی

- هیچ داده واقعی مشتری را در تست/محیط توسعه وارد نکنید.
- `DEBUG=False`, secret یکتا، `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, HTTPS و کلید بکاپ مستقل را در production کنترل کنید.
- بررسی مجوز باید برای همه endpointها ادامه‌دار باشد؛ admin Django و هر کاربر superuser دسترسی گسترده دارد.
- SQLite رمزنگاری‌شده نیست؛ رمزنگاری بکاپ جایگزین رمزنگاری دیسک/کنترل دسترسی سرور نیست.
- آمار «مبلغ بیمه» به معنی وجه وصول‌شده، فروش حسابداری یا سود نیست.
