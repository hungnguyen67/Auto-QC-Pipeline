# Deploy T022 to ZCloud VPS

This deployment targets the Cloud Starter VPS (1 vCPU, 2 GiB RAM) and the existing Render PostgreSQL database. The systemd service is capped at 1,600 MiB (about 80% of 2 GiB), with a 1,400 MiB soft pressure threshold and no service swap. The remaining memory is reserved for Ubuntu and Nginx.

## Secrets required before deployment

- Create a new Render PostgreSQL credential after rotating the credential exposed during setup. Use the Render external database URL and restrict inbound access to this VPS's public IP when possible.
- Set the Groq API key used by the app in `/etc/t022/t022.env`; do not commit it.
- Put both secret values only in `/etc/t022/t022.env` on the VPS. Never commit that file.

## Install

Run as root on Ubuntu Server 24.04 after SSH access is configured:

```bash
apt-get update
apt-get install -y git python3-venv python3-dev build-essential nginx
adduser --system --group --home /var/lib/t022 t022
install -d -o t022 -g t022 -m 0750 /opt/t022 /etc/t022
```

Deploy the `codex/zcloud-vps-deploy` branch into `/opt/t022`, then install its Python dependencies:

```bash
sudo -u t022 git clone --branch codex/zcloud-vps-deploy-render --single-branch <REPOSITORY_URL> /opt/t022/app
sudo -u t022 python3 -m venv /opt/t022/app/.venv
sudo -u t022 /opt/t022/app/.venv/bin/pip install --no-cache-dir -r /opt/t022/app/requirements.txt
```

Copy `deploy/zcloud/t022.env.example` to `/etc/t022/t022.env`, replace the placeholders, and protect it:

```bash
install -o root -g t022 -m 0640 /opt/t022/app/deploy/zcloud/t022.env.example /etc/t022/t022.env
```

Install the service and Nginx configuration:

```bash
install -o root -g root -m 0644 /opt/t022/app/deploy/zcloud/t022.service /etc/systemd/system/t022.service
install -o root -g root -m 0644 /opt/t022/app/deploy/zcloud/nginx-t022.conf /etc/nginx/sites-available/t022
ln -sfn /etc/nginx/sites-available/t022 /etc/nginx/sites-enabled/t022
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl daemon-reload
systemctl enable --now nginx t022
```

## Verify the memory cap and service

```bash
systemctl show t022 -p MemoryHigh -p MemoryMax -p MemorySwapMax
systemctl status t022 --no-pager
journalctl -u t022 -n 100 --no-pager
curl -fsS http://127.0.0.1:8000/api/config
```

`MemoryMax=1600M` is a hard per-service cgroup limit. If the app reaches it, Linux can terminate the service process; systemd will restart it. Large QC uploads or several simultaneous workloads may therefore fail under the cap.
