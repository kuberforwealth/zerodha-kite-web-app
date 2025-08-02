# AWS EC2 Deployment Guide

This guide will walk you through deploying the Zerodha Kite Connect Web App on AWS EC2.

## Prerequisites

- AWS Account
- Domain name (optional, but recommended)
- Zerodha Kite Connect API credentials

## Step 1: Launch EC2 Instance

1. **Log in to AWS Console** and navigate to EC2
2. **Click "Launch Instance"**
3. **Configure the instance:**
   - **AMI**: Ubuntu Server 22.04 LTS
   - **Instance Type**: t2.micro (free tier) or t2.small for better performance
   - **Storage**: 8GB (default) or more if needed
   - **Security Group**: Create new with these rules:
     - SSH (22) - Your IP only
     - HTTP (80) - Anywhere
     - HTTPS (443) - Anywhere
   - **Key Pair**: Create new and download the .pem file

## Step 2: Connect to Your Instance

```bash
# Make your key file secure
chmod 400 your-key-file.pem

# Connect to your instance
ssh -i your-key-file.pem ubuntu@your-ec2-public-ip
```

## Step 3: Set Up the Server

```bash
# Update the system
sudo apt update && sudo apt upgrade -y

# Install required packages
sudo apt install -y python3 python3-pip python3-venv nginx supervisor git

# Install Certbot for SSL (if using a domain)
sudo apt install -y certbot python3-certbot-nginx
```

## Step 4: Deploy Your Application

### Option 1: Clone from GitHub (Recommended)

```bash
# Clone your repository
git clone https://github.com/yourusername/zerodha-kite-web-app.git
cd zerodha-kite-web-app

# Run the setup script
chmod +x setup.sh
./setup.sh
```

### Option 2: Upload via SCP

```bash
# From your local machine
scp -i your-key-file.pem -r /path/to/your/app ubuntu@your-ec2-public-ip:/home/ubuntu/zerodha-kite-web-app
```

## Step 5: Configure Environment

```bash
# Create your production .env file
cp .env.example .env
nano .env
```

Set these values in your `.env` file:
```env
FLASK_ENV=production
SECRET_KEY=your_very_secure_random_key_here
KITE_API_KEY=your_zerodha_api_key
KITE_API_SECRET=your_zerodha_api_secret
HOST=0.0.0.0
PORT=5000
LOG_LEVEL=INFO
```

## Step 6: Configure Nginx

```bash
sudo nano /etc/nginx/sites-available/kite-app
```

Add this configuration:
```nginx
server {
    listen 80;
    server_name your-domain.com www.your-domain.com;  # Or your EC2 public IP

    location / {
        proxy_pass http://localhost:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Optional: Serve static files directly
    location /static {
        alias /home/ubuntu/zerodha-kite-web-app/static;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

Enable the site:
```bash
sudo ln -s /etc/nginx/sites-available/kite-app /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

## Step 7: Set Up Supervisor

```bash
sudo nano /etc/supervisor/conf.d/kite-app.conf
```

Add this configuration:
```ini
[program:kite-app]
directory=/home/ubuntu/zerodha-kite-web-app
command=/home/ubuntu/zerodha-kite-web-app/venv/bin/gunicorn -w 4 -b 127.0.0.1:5000 'kite_web_app:app'
autostart=true
autorestart=true
stderr_logfile=/var/log/kite-app/kite-app.err.log
stdout_logfile=/var/log/kite-app/kite-app.out.log
environment=FLASK_ENV=production
user=ubuntu
```

Start the application:
```bash
sudo mkdir -p /var/log/kite-app
sudo chown ubuntu:ubuntu /var/log/kite-app
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start kite-app
```

## Step 8: Configure SSL (Optional but Recommended)

If you have a domain name:

```bash
# Get SSL certificate
sudo certbot --nginx -d your-domain.com -d www.your-domain.com

# Set up automatic renewal
sudo crontab -e
# Add this line:
0 12 * * * /usr/bin/certbot renew --quiet
```

## Step 9: Set Up Elastic IP (Recommended)

1. Go to EC2 Dashboard > Elastic IPs
2. Allocate a new Elastic IP
3. Associate it with your instance
4. Update your DNS records if using a domain

## Step 10: Update Zerodha API Settings

1. Go to [Zerodha Developer Console](https://developers.kite.trade/)
2. Update your app's redirect URL to:
   - With domain: `https://your-domain.com/`
   - Without domain: `http://your-elastic-ip/`

## Step 11: Test Your Deployment

Your application should now be accessible at:
- With domain: `https://your-domain.com/`
- Without domain: `http://your-elastic-ip/`

## Monitoring and Maintenance

### Check Application Status

```bash
# Check if the app is running
sudo supervisorctl status kite-app

# View application logs
sudo tail -f /var/log/kite-app/kite-app.out.log
sudo tail -f /var/log/kite-app/kite-app.err.log

# Check Nginx logs
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```

### Restart Services

```bash
# Restart the application
sudo supervisorctl restart kite-app

# Restart Nginx
sudo systemctl restart nginx
```

### Update Your Application

```bash
cd /home/ubuntu/zerodha-kite-web-app
git pull origin main
sudo supervisorctl restart kite-app
```

## Security Best Practices

1. **Firewall Configuration**
   ```bash
   sudo ufw allow ssh
   sudo ufw allow http
   sudo ufw allow https
   sudo ufw enable
   ```

2. **Regular Updates**
   ```bash
   sudo apt update && sudo apt upgrade -y
   ```

3. **Backup Important Data**
   ```bash
   # Create backup script
   #!/bin/bash
   BACKUP_DIR="/home/ubuntu/backups"
   mkdir -p $BACKUP_DIR
   cp /home/ubuntu/zerodha-kite-web-app/.env $BACKUP_DIR/env_$(date +%Y%m%d).backup
   ```

## Troubleshooting

### Common Issues

1. **502 Bad Gateway**
   - Check if the application is running: `sudo supervisorctl status kite-app`
   - Check application logs for errors

2. **Permission Denied**
   - Ensure proper file permissions: `chmod +x setup.sh`
   - Check log file permissions

3. **SSL Certificate Issues**
   - Verify domain DNS settings
   - Check Certbot logs: `sudo tail -f /var/log/letsencrypt/letsencrypt.log`

### Performance Optimization

1. **Increase Gunicorn Workers**
   ```ini
   # In supervisor config
   command=/home/ubuntu/zerodha-kite-web-app/venv/bin/gunicorn -w 8 -b 127.0.0.1:5000 'kite_web_app:app'
   ```

2. **Enable Nginx Caching**
   ```nginx
   # Add to Nginx config
   location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg)$ {
       expires 1y;
       add_header Cache-Control "public, immutable";
   }
   ```

## Cost Optimization

1. **Use t2.micro for development** (free tier eligible)
2. **Monitor usage** with AWS CloudWatch
3. **Set up billing alerts** in AWS Console
4. **Stop instances** when not in use (development only)

Your Zerodha Kite Connect Web App should now be successfully deployed on AWS EC2!