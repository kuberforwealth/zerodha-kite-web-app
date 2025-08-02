# Zerodha Kite Connect Web Application

A comprehensive web application for managing your Zerodha portfolio with advanced technical analysis features including EMA-based GTT order placement.

## Features

- 🔐 **Secure Authentication** - OAuth integration with Zerodha Kite Connect API
- 📊 **Portfolio Analysis** - View holdings with real-time P&L calculations
- 📈 **Technical Indicators** - EMA 10 and EMA 20 calculations for all holdings
- 🎯 **Trading Signals** - BULLISH/BEARISH signals based on EMA crossover
- 🤖 **Automated GTT Orders** - Place GTT orders based on EMA values
- 📱 **Responsive Design** - Works on desktop and mobile devices
- 🔄 **Scheduler Support** - Daily automated GTT order placement at 9:16 AM

## Screenshots

### Dashboard
![Dashboard](https://via.placeholder.com/800x400?text=Dashboard+Screenshot)

### Holdings with EMA Analysis
![Holdings](https://via.placeholder.com/800x400?text=Holdings+with+EMA+Analysis)

### GTT Order Placement
![GTT Orders](https://via.placeholder.com/800x400?text=GTT+Order+Placement)

## Quick Start

### Prerequisites

- Python 3.8 or higher
- Zerodha Kite Connect API credentials
- Virtual environment (recommended)

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/zerodha-kite-web-app.git
   cd zerodha-kite-web-app
   ```

2. **Run the setup script**
   ```bash
   chmod +x setup.sh
   ./setup.sh
   ```

3. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your API credentials
   ```

4. **Run the application**
   ```bash
   # Development mode
   python3 kite_web_app.py
   
   # Production mode
   export FLASK_ENV=production
   gunicorn -w 4 -b 0.0.0.0:5000 'kite_web_app:app'
   ```

5. **Access the application**
   - Open your browser and go to `http://localhost:5000`

## Configuration

### Environment Variables

Create a `.env` file with the following variables:

```env
# Zerodha Kite Connect API Credentials
KITE_API_KEY=your_api_key_here
KITE_API_SECRET=your_api_secret_here

# Flask Settings
SECRET_KEY=your_secure_random_key_here
FLASK_ENV=development  # Change to 'production' for production

# Application Settings
PORT=5000
HOST=0.0.0.0

# Logging Settings
LOG_LEVEL=INFO
LOG_FILE=app.log
```

### Zerodha API Setup

1. Go to [Zerodha Developer Console](https://developers.kite.trade/)
2. Create a new app
3. Set the redirect URL to your application URL
4. Copy the API key and secret to your `.env` file

## Deployment

### AWS EC2 Deployment

1. **Launch an EC2 instance** (Ubuntu 22.04 LTS recommended)
2. **Clone the repository** on your server
3. **Run the setup script**
4. **Configure Nginx** as a reverse proxy
5. **Set up Supervisor** for process management
6. **Configure SSL** with Let's Encrypt (optional)

Detailed deployment instructions are available in the [AWS Deployment Guide](docs/aws-deployment.md).

### Docker Deployment (Coming Soon)

Docker support will be added in a future release.

## Usage

### Command Line Interface

The application also includes a CLI version for advanced users:

```bash
# View holdings with EMA analysis
python3 kite_app.py

# Place GTT orders immediately
python3 kite_app.py --place-gtt --ema-type EMA10 --percentage 2.0

# Schedule daily GTT orders
python3 kite_app.py --schedule
```

### Web Interface

1. **Login** - Authenticate with your Zerodha credentials
2. **View Holdings** - See your portfolio with EMA analysis
3. **Place GTT Orders** - Set up automated stop-loss orders
4. **Monitor Results** - Track GTT order placement results

## Technical Details

### Architecture

- **Backend**: Flask (Python)
- **Frontend**: Bootstrap 5 (CDN)
- **Database**: File-based token storage
- **API**: Zerodha Kite Connect API
- **Technical Analysis**: Pandas for EMA calculations

### Key Components

- `kite_web_app.py` - Main web application
- `kite_app.py` - CLI version with scheduler
- `config.py` - Configuration management
- `templates/` - HTML templates
- `requirements.txt` - Python dependencies

## API Endpoints

- `GET /` - Home page
- `GET /login` - Initiate Zerodha login
- `GET /holdings` - View holdings with EMA analysis
- `GET /positions` - View current positions
- `GET|POST /gtt` - GTT order management
- `GET /logout` - Logout

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Security

- Never commit your `.env` file or API credentials
- Use strong, unique secret keys in production
- Enable HTTPS in production environments
- Regularly rotate your API keys

## Troubleshooting

### Common Issues

1. **"No holdings found"** - Check API permissions in Zerodha developer console
2. **Authentication errors** - Verify API credentials and redirect URL
3. **GTT order failures** - Ensure you have sufficient permissions and valid trigger prices

### Logs

Check application logs for detailed error information:
```bash
tail -f app.log
```

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Disclaimer

This software is for educational and personal use only. Trading in financial markets involves risk. The authors are not responsible for any financial losses incurred through the use of this software.

## Support

- 📧 Email: support@yourapp.com
- 🐛 Issues: [GitHub Issues](https://github.com/yourusername/zerodha-kite-web-app/issues)
- 📖 Documentation: [Wiki](https://github.com/yourusername/zerodha-kite-web-app/wiki)

## Changelog

### v1.0.0 (Current)
- Initial release
- Web interface for portfolio management
- EMA-based technical analysis
- GTT order placement
- AWS deployment support

---

Made with ❤️ for the trading community