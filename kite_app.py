#!/usr/bin/env python3
"""
Zerodha Kite Connect App - Holdings Fetcher and GTT Order Manager
This script connects to Zerodha Kite API and fetches your current holdings,
pledged holdings, calculates EMA 10 and EMA 20 for all holdings, and
can place GTT orders based on EMA values at scheduled times.
"""
import os
import webbrowser
import time
import schedule
import argparse
import sys
from urllib.parse import parse_qs
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import datetime
from datetime import timedelta
import pandas as pd
import numpy as np
from dotenv import load_dotenv
from kiteconnect import KiteConnect

# Load environment variables
load_dotenv()

# Kite Connect API credentials
API_KEY = os.getenv("KITE_API_KEY")
API_SECRET = os.getenv("KITE_API_SECRET")
PORT = 8080
TOKEN_FILE = "kite_token.json"

# Initialize Kite Connect
kite = KiteConnect(api_key=API_KEY)

# Global variable to store the request token
request_token = None

class RequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global request_token
        
        # Parse the query parameters
        query_components = parse_qs(self.path.split('?')[1]) if '?' in self.path else {}
        
        if 'request_token' in query_components:
            request_token = query_components['request_token'][0]
            
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            
            response_content = """
            <html>
            <body>
                <h1>Authentication Successful!</h1>
                <p>You can close this window and return to the application.</p>
                <script>window.close();</script>
            </body>
            </html>
            """
            self.wfile.write(response_content.encode())
        else:
            self.send_response(400)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(b'Invalid request')

def save_token(access_token):
    """Save access token to file with expiry date (valid for 1 day)"""
    expiry = (datetime.datetime.now() + datetime.timedelta(days=1)).timestamp()
    token_data = {
        "access_token": access_token,
        "expiry": expiry
    }
    
    with open(TOKEN_FILE, "w") as f:
        json.dump(token_data, f)
    print(f"Access token saved to {TOKEN_FILE}")

def load_token():
    """Load access token from file if it exists and is not expired"""
    try:
        if not os.path.exists(TOKEN_FILE):
            return None
            
        with open(TOKEN_FILE, "r") as f:
            token_data = json.load(f)
            
        # Check if token is expired
        if datetime.datetime.now().timestamp() > token_data.get("expiry", 0):
            print("Saved token has expired")
            return None
            
        access_token = token_data.get("access_token")
        if access_token:
            print("Using saved access token")
            kite.set_access_token(access_token)
            return access_token
            
        return None
    except Exception as e:
        print(f"Error loading token: {e}")
        return None

def get_access_token():
    """Generate login URL and get request token, then generate access token"""
    global request_token
    
    # Try to load existing token first
    saved_token = load_token()
    if saved_token:
        return saved_token
    
    print("No valid saved token found. Starting new authentication...")
    
    # Get the login URL
    login_url = kite.login_url()
    print(f"Opening login page in browser: {login_url}")
    
    # Open the login URL in the default browser
    webbrowser.open(login_url)
    
    # Start a local server to receive the callback
    server_address = ('localhost', PORT)
    httpd = HTTPServer(server_address, RequestHandler)
    print(f"Starting server at http://localhost:{PORT}")
    print("Waiting for authentication...")
    
    # Handle one request and then shut down
    httpd.handle_request()
    
    if request_token:
        try:
            # Generate session
            data = kite.generate_session(request_token, api_secret=API_SECRET)
            access_token = data["access_token"]
            print("Authentication successful!")
            
            # Set the access token
            kite.set_access_token(access_token)
            
            # Save the token for future use
            save_token(access_token)
            
            return access_token
        except Exception as e:
            print(f"Authentication failed: {e}")
            return None
    else:
        print("No request token received")
        return None

def calculate_ema(historical_data, period=10):
    """Calculate Exponential Moving Average for the given historical data"""
    if historical_data.empty:
        return None
    
    # Convert to pandas DataFrame if it's not already
    if not isinstance(historical_data, pd.DataFrame):
        df = pd.DataFrame(historical_data)
    else:
        df = historical_data.copy()
    
    # Calculate EMA
    ema = df['close'].ewm(span=period, adjust=False).mean()
    return ema.iloc[-1] if not ema.empty else None

def get_historical_data(instrument_token, days=30):
    """Fetch historical data for the given instrument token"""
    try:
        # Calculate date range (last 30 days)
        to_date = datetime.datetime.now().date()
        from_date = to_date - timedelta(days=days)
        
        # Fetch historical data
        historical_data = kite.historical_data(
            instrument_token=instrument_token,
            from_date=from_date,
            to_date=to_date,
            interval="day"
        )
        
        return pd.DataFrame(historical_data)
    except Exception as e:
        print(f"Error fetching historical data: {e}")
        return pd.DataFrame()

def get_holdings():
    """Fetch and display current holdings with EMA calculations"""
    try:
        # Use the common function to get holdings with EMA data
        holdings_data = get_holdings_with_ema()
        
        if not holdings_data:
            print("No holdings found in your account.")
        else:
            print("\n===== YOUR CURRENT HOLDINGS WITH EMA ANALYSIS =====\n")
            print(f"{'Symbol':<15} {'Quantity':<8} {'Avg Price':<10} {'LTP':<10} {'P&L':<10} {'EMA10':<10} {'EMA20':<10} {'Signal':<10}")
            print("-" * 85)
            
            total_investment = 0
            total_current_value = 0
            
            for holding in holdings_data:
                symbol = holding['tradingsymbol']
                quantity = holding['quantity']
                avg_price = holding['average_price']
                ltp = holding['last_price']
                pnl = holding['pnl']
                ema10 = holding['ema10']
                ema20 = holding['ema20']
                signal = holding['signal']
                
                total_investment += avg_price * quantity
                total_current_value += ltp * quantity
                
                # Format EMAs for display
                ema10_display = f"{ema10:.2f}" if ema10 else "N/A"
                ema20_display = f"{ema20:.2f}" if ema20 else "N/A"
                
                print(f"{symbol:<15} {quantity:<8} {avg_price:<10.2f} {ltp:<10.2f} {pnl:<10.2f} {ema10_display:<10} {ema20_display:<10} {signal:<10}")
            
            print("-" * 85)
            total_pnl = total_current_value - total_investment
            total_pnl_percent = (total_pnl / total_investment) * 100 if total_investment > 0 else 0
            
            print(f"Total Investment: ₹{total_investment:.2f}")
            print(f"Current Value: ₹{total_current_value:.2f}")
            print(f"Overall P&L: ₹{total_pnl:.2f} ({total_pnl_percent:.2f}%)")
        
        # Get pledged holdings
        get_pledged_holdings()
        
    except Exception as e:
        print(f"Error fetching holdings: {e}")

def get_pledged_holdings():
    """Fetch and display pledged holdings"""
    try:
        # The correct method is to use the margins API to get pledge details
        margins = kite.margins()
        
        # Check if there's pledge information available
        if not margins or 'equity' not in margins or 'pledged' not in margins['equity']:
            print("\nNo pledged holdings information available.")
            return
            
        pledged_info = margins['equity']['pledged']
        
        if not pledged_info or float(pledged_info.get('count', 0)) == 0:
            print("\nNo pledged holdings found in your account.")
            return
            
        print("\n===== YOUR PLEDGED HOLDINGS SUMMARY =====\n")
        print(f"Total pledged value: ₹{float(pledged_info.get('value', 0)):.2f}")
        print(f"Number of pledged securities: {pledged_info.get('count', 0)}")
        
        # For detailed pledge holdings, we need to use a different approach
        # Try to get collateral holdings which includes pledged securities
        collateral = kite.margins(segment="equity")
        if 'collateral' in collateral:
            collaterals = collateral.get('collateral', [])
            
            if collaterals:
                print("\n===== COLLATERAL DETAILS =====\n")
                print(f"{'Type':<15} {'Value':<15} {'Category':<15}")
                print("-" * 45)
                
                for item in collaterals:
                    coll_type = item.get('type', 'N/A')
                    value = item.get('value', 0)
                    category = item.get('category', 'N/A')
                    
                    print(f"{coll_type:<15} {float(value):<15.2f} {category:<15}")
                
                print("-" * 45)
        
    except Exception as e:
        print(f"Error fetching pledged holdings: {e}")

def place_gtt_order(instrument_token, tradingsymbol, exchange, last_price, trigger_price, quantity, transaction_type="SELL"):
    """Place a GTT order based on the given parameters"""
    try:
        # Round prices to 2 decimal places to ensure they're valid
        trigger_price = round(trigger_price, 2)
        last_price = round(last_price, 2)
        
        # Ensure quantity is a valid integer
        quantity = int(quantity)
        if quantity <= 0:
            print(f"Skipping {tradingsymbol}: Invalid quantity {quantity}")
            return None
        
        # For GTT orders, we need to ensure the trigger price is valid
        # For SELL orders, trigger price must be below current price
        if transaction_type == "SELL" and trigger_price >= last_price:
            # Set trigger price to 1% below current price if it's not already below
            trigger_price = round(last_price * 0.99, 2)
            print(f"Adjusted trigger price to ₹{trigger_price:.2f} (below current price)")
        
        # Calculate a limit price that's slightly better than trigger price
        limit_price = round(trigger_price * 0.995, 2) if transaction_type == "SELL" else round(trigger_price * 1.005, 2)
        
        # First check for existing GTT orders for this symbol
        try:
            gtt_orders = kite.get_gtts()
            for gtt in gtt_orders:
                if 'tradingsymbol' in gtt and gtt['tradingsymbol'] == tradingsymbol:
                    print(f"Found existing GTT order for {tradingsymbol}. Deleting it first.")
                    kite.delete_gtt(gtt['id'])
                    print(f"Deleted GTT ID: {gtt['id']}")
                    # Wait a moment to ensure deletion is processed
                    time.sleep(1)
        except Exception as list_error:
            print(f"Note: Could not check/delete existing GTT orders: {list_error}")
        
        # Define the orders to be placed when the trigger is hit - with proper price
        orders = [{
            "exchange": exchange,
            "tradingsymbol": tradingsymbol,
            "transaction_type": transaction_type,
            "quantity": quantity,
            "order_type": "LIMIT",
            "product": "CNC",
            "price": limit_price
        }]
        
        # Try the standard approach for placing GTT
        try:
            result = kite.place_gtt(
                trigger_type="single",
                tradingsymbol=tradingsymbol,
                exchange=exchange,
                trigger_values=[trigger_price],
                last_price=last_price,
                orders=orders
            )
            print(f"GTT order placed for {tradingsymbol} at trigger price ₹{trigger_price:.2f}. Trigger ID: {result['trigger_id']}")
            return result['trigger_id']
        except Exception as e:
            # If that fails, try with a market order but still include price
            print(f"Standard GTT placement failed: {e}. Trying with market order...")
            
            market_orders = [{
                "exchange": exchange,
                "tradingsymbol": tradingsymbol,
                "transaction_type": transaction_type,
                "quantity": quantity,
                "order_type": "MARKET",
                "product": "CNC",
                "price": limit_price  # Include price even for market orders
            }]
            
            try:
                result = kite.place_gtt(
                    trigger_type="single",
                    tradingsymbol=tradingsymbol,
                    exchange=exchange,
                    trigger_values=[trigger_price],
                    last_price=last_price,
                    orders=market_orders
                )
                print(f"GTT order placed for {tradingsymbol} at trigger price ₹{trigger_price:.2f}. Trigger ID: {result['trigger_id']}")
                return result['trigger_id']
            except Exception as e2:
                print(f"All GTT placement attempts failed for {tradingsymbol}")
                raise e2
            
    except Exception as e:
        print(f"Error placing GTT order for {tradingsymbol}: {e}")
        # Print more detailed error information
        print(f"Details - Symbol: {tradingsymbol}, Exchange: {exchange}, Trigger: {trigger_price}, Last: {last_price}, Quantity: {quantity}")
        return None

def get_holdings_with_ema():
    """Fetch holdings with EMA calculations and return the data"""
    try:
        holdings_data = []
        holdings = kite.holdings()
        
        if not holdings:
            print("No holdings found in your account.")
            return []
        
        for holding in holdings:
            try:
                symbol = holding['tradingsymbol']
                exchange = holding['exchange']
                quantity = holding['quantity']
                avg_price = holding['average_price']
                ltp = holding['last_price']
                pnl = holding['pnl']
                instrument_token = holding['instrument_token']
                
                # Get historical data and calculate EMAs
                historical_data = get_historical_data(instrument_token)
                
                # Only calculate EMAs if we have enough historical data
                ema10 = None
                ema20 = None
                signal = "N/A"
                
                if not historical_data.empty and len(historical_data) >= 20:
                    ema10 = calculate_ema(historical_data, 10)
                    ema20 = calculate_ema(historical_data, 20)
                    
                    # Determine signal based on EMA crossover
                    if ema10 and ema20:
                        if ema10 > ema20:
                            signal = "BULLISH"
                        elif ema10 < ema20:
                            signal = "BEARISH"
                        else:
                            signal = "NEUTRAL"
                
                holdings_data.append({
                    'tradingsymbol': symbol,
                    'exchange': exchange,
                    'quantity': quantity,
                    'average_price': avg_price,
                    'last_price': ltp,
                    'pnl': pnl,
                    'instrument_token': instrument_token,
                    'ema10': ema10,
                    'ema20': ema20,
                    'signal': signal
                })
                
            except Exception as e:
                print(f"Error processing holding {holding.get('tradingsymbol', 'Unknown')}: {e}")
                continue
                
        return holdings_data
    except Exception as e:
        print(f"Error fetching holdings: {e}")
        return []

def place_gtt_orders_based_on_ema(ema_type="EMA10", percentage=2.0):
    """Place GTT orders for all holdings based on the specified EMA type"""
    print(f"\n===== PLACING GTT ORDERS BASED ON {ema_type} =====\n")
    print(f"Using {percentage}% below {ema_type} as trigger price")
    
    # Get holdings with EMA data
    holdings = get_holdings_with_ema()
    
    if not holdings:
        print("No holdings to place GTT orders for.")
        return
    
    # Place GTT orders for each holding
    for holding in holdings:
        symbol = holding['tradingsymbol']
        exchange = holding['exchange']
        quantity = holding['quantity']
        ltp = holding['last_price']
        
        # Get the EMA value based on the specified type
        ema_value = holding['ema10'] if ema_type == "EMA10" else holding['ema20']
        
        if not ema_value:
            print(f"Skipping {symbol}: No {ema_type} value available")
            continue
        
        # Calculate trigger price (EMA value minus percentage)
        trigger_price = ema_value * (1 - percentage/100)
        
        # Place GTT order
        print(f"Setting GTT for {symbol}: Current price ₹{ltp:.2f}, {ema_type} ₹{ema_value:.2f}, Trigger ₹{trigger_price:.2f}")
        place_gtt_order(
            instrument_token=holding['instrument_token'],
            tradingsymbol=symbol,
            exchange=exchange,
            last_price=ltp,
            trigger_price=trigger_price,
            quantity=quantity
        )
    
    print("\nGTT orders placement completed.")

def schedule_gtt_orders():
    """Schedule GTT orders to be placed at 9:16 AM every day"""
    print("Scheduling GTT orders to be placed at 9:16 AM every day...")
    
    # Schedule the job
    schedule.every().day.at("09:16").do(place_gtt_orders_based_on_ema)
    
    print("Scheduler started. Press Ctrl+C to exit.")
    
    # Keep the scheduler running
    try:
        while True:
            schedule.run_pending()
            time.sleep(60)  # Check every minute
    except KeyboardInterrupt:
        print("Scheduler stopped.")

def main():
    """Main function to run the application"""
    if not API_KEY or not API_SECRET:
        print("Error: API credentials not found!")
        print("Please create a .env file with KITE_API_KEY and KITE_API_SECRET")
        return
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Zerodha Kite Connect App')
    parser.add_argument('--schedule', action='store_true', help='Schedule GTT orders at 9:16 AM daily')
    parser.add_argument('--place-gtt', action='store_true', help='Place GTT orders immediately')
    parser.add_argument('--ema-type', choices=['EMA10', 'EMA20'], default='EMA10', help='EMA type to use for GTT orders')
    parser.add_argument('--percentage', type=float, default=2.0, help='Percentage below EMA for trigger price')
    
    args = parser.parse_args()
    
    # Get access token
    access_token = get_access_token()
    
    if not access_token:
        print("Failed to authenticate. Please try again.")
        return
    
    # Execute based on command line arguments
    if args.schedule:
        schedule_gtt_orders()
    elif args.place_gtt:
        place_gtt_orders_based_on_ema(args.ema_type, args.percentage)
    else:
        # Default behavior: show holdings
        get_holdings()

if __name__ == "__main__":
    main()