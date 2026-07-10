# Upgrade v0.2 dan Dashboard Domain

## 1. Backup lalu timpa project
Ekstrak ZIP v0.2 dan salin seluruh isinya ke folder project yang sama. File `.env` lama jangan dihapus.

## 2. Update dependency
```bash
cd ~/AI-Learn/jeny-hermes-teacher-loop
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main doctor
```

## 3. Tes lokal dashboard
```bash
chmod +x scripts/*.sh
./scripts/run-dashboard.sh
```
Buka terminal SSH lain:
```bash
curl http://127.0.0.1:8787/api/health
```
Tekan Ctrl+C setelah tes.

## 4. Install service
```bash
sudo cp deploy/ai-learn.service /etc/systemd/system/ai-learn.service
sudo systemctl daemon-reload
sudo systemctl enable --now ai-learn
sudo systemctl status ai-learn --no-pager
```

## 5. DNS
Pada pengelola DNS `sixbro.web.id`, buat record A:
- Host: `learn`
- Value: IP publik VPS
- TTL: Auto

## 6. Nginx + password
```bash
sudo apt update
sudo apt install -y nginx apache2-utils
sudo htpasswd -c /etc/nginx/.htpasswd-ai-learn alif
sudo cp deploy/nginx-learn.sixbro.web.id.conf /etc/nginx/sites-available/learn.sixbro.web.id
sudo ln -s /etc/nginx/sites-available/learn.sixbro.web.id /etc/nginx/sites-enabled/learn.sixbro.web.id
sudo nginx -t
sudo systemctl reload nginx
```

## 7. HTTPS
Setelah DNS sudah mengarah:
```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d learn.sixbro.web.id
```

## 8. Log diagnosis
```bash
journalctl -u ai-learn -f
sudo tail -f /var/log/nginx/error.log
```

## Bukti Hermes
Dashboard mencatat metadata student (`hermes_binary`, model, provider), lalu backend benar-benar memanggil `hermes -z`. Jawaban lengkap Hermes disimpan sebagai event `student_answer` dan tampil di Live Learning Room.
