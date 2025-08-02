#!/usr/bin/env python3
"""
Zerodha Kite Connect Web App
This web application provides a UI for the Kite Connect functionality:
- Login and authentication
- Viewing holdings with EMA analysis
- Placing GTT orders based on EMA values
"""
import os
import webbrowser
import time
import json
import logging
import datetime
from datetime import timedelta
import pandas as pd
import numpy as np
from flask import Flask, render_template, request, redirect, url_for, flash, session
from kiteconnect import KiteConnect
from config import active_config

# Configure logging
logging.basicConfig(
    level=getattr(logging, active_config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(active_config.LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(active_config)

# Initialize Kite Connect
kite = KiteConnect(api_key=active_config.KITE_API_KEY)

def calculate_ema(historical_data, period=10):
    """Calculate Exponential Moving Average for the given historical data"""
    if historical_data.empty:
        return None
    
    try:
        # Convert to pandas DataFrame if it's not already
        if not isinstance(historical_data, pd.DataFrame):
            df = pd.DataFrame(historical_data)
        else:
            df = historical_data.copy()
        
        # Calculate EMA
        ema = df['close'].ewm(span=period, adjust=False).mean()
        return ema.iloc[-1] if not ema.empty else None
    except Exception as e:
        logger.error(f"Error calculating EMA: {e}")
        return None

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
        logger.error(f"Error fetching historical data for token {instrument_token}: {e}")
        return pd.DataFrame()

def get_holdings_with_ema():
    """Fetch holdings with EMA calculations and return the data"""
    try:
        logger.info("Fetching holdings data")
        
        # Debug: Check if we have a valid access token
        logger.debug(f"Access token set: {bool(kite.access_token)}")
        
        # Try to get user profile to verify authentication
        try:
            profile = kite.profile()
            logger.info(f"Authenticated as: {profile.get('user_name', 'Unknown')}")
        except Exception as profile_error:
            logger.error(f"Error getting profile: {profile_error}")
        
        # Try to get holdings
        try:
            holdings = kite.holdings()
            logger.info(f"Holdings API response received. Count: {len(holdings)}")
        except Exception as holdings_error:
            logger.error(f"Error in holdings API call: {holdings_error}")
            # Try an alternative approach - get positions
            try:
                positions = kite.positions()
                logger.info(f"Positions available: {bool(positions)}")
                if positions and 'day' in positions:
                    logger.info(f"Day positions count: {len(positions['day'])}")
                if positions and 'net' in positions:
                    logger.info(f"Net positions count: {len(positions['net'])}")
            except Exception as pos_error:
                logger.error(f"Error getting positions: {pos_error}")
            return []
        
        # If we got here, we have holdings
        holdings_data = []
        
        if not holdings:
            logger.info("No holdings found in account (empty list returned by API)")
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
                
                logger.debug(f"Processing holding: {symbol}, Qty: {quantity}")
                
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
                logger.error(f"Error processing holding {holding.get('tradingsymbol', 'Unknown')}: {e}")
                continue
                
        return holdings_data
    except Exception as e:
        logger.error(f"Error fetching holdings: {e}")
        return []

def place_gtt_order(instrument_token, tradingsymbol, exchange, last_price, trigger_price, quantity, transaction_type="SELL"):
    """Place a GTT order based on the given parameters"""
    try:
        # Round prices to 2 decimal places to ensure they're valid
        trigger_price = round(trigger_price, 2)
        last_price = round(last_price, 2)
        
        # Ensure quantity is a valid integer
        quantity = int(quantity)
        if quantity <= 0:
            logger.warning(f"Skipping {tradingsymbol}: Invalid quantity {quantity}")
            return None
        
        # For GTT orders, we need to ensure the trigger price is valid
        # For SELL orders, trigger price must be below current price
        if transaction_type == "SELL" and trigger_price >= last_price:
            # Set trigger price to 1% below current price if it's not already below
            trigger_price = round(last_price * 0.99, 2)
            logger.info(f"Adjusted trigger price to ₹{trigger_price:.2f} (below current price)")
        
        # Calculate a limit price that's slightly better than trigger price
        limit_price = round(trigger_price * 0.995, 2) if transaction_type == "SELL" else round(trigger_price * 1.005, 2)
        
        # First check for existing GTT orders for this symbol
        try:
            gtt_orders = kite.get_gtts()
            for gtt in gtt_orders:
                if 'tradingsymbol' in gtt and gtt['tradingsymbol'] == tradingsymbol:
                    logger.info(f"Found existing GTT order for {tradingsymbol}. Deleting it first.")
                    kite.delete_gtt(gtt['id'])
                    logger.info(f"Deleted GTT ID: {gtt['id']}")
                    # Wait a moment to ensure deletion is processed
                    time.sleep(1)
        except Exception as list_error:
            logger.warning(f"Could not check/delete existing GTT orders: {list_error}")
        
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
            logger.info(f"GTT order placed for {tradingsymbol} at trigger price ₹{trigger_price:.2f}. Trigger ID: {result['trigger_id']}")
            return result['trigger_id']
        except Exception as e:
            # If that fails, try with a market order but still include price
            logger.warning(f"Standard GTT placement failed: {e}. Trying with market order...")
            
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
                logger.info(f"GTT order placed for {tradingsymbol} at trigger price ₹{trigger_price:.2f}. Trigger ID: {result['trigger_id']}")
                return result['trigger_id']
            except Exception as e2:
                logger.error(f"All GTT placement attempts failed for {tradingsymbol}")
                raise e2
            
    except Exception as e:
        logger.error(f"Error placing GTT order for {tradingsymbol}: {e}")
        # Log detailed error information
        logger.error(f"Details - Symbol: {tradingsymbol}, Exchange: {exchange}, Trigger: {trigger_price}, Last: {last_price}, Quantity: {quantity}")
        return None

# Routes
@app.route('/')
def index():
    """Home page with login status and options"""
    # Check if this is a callback from Zerodha with a request token
    request_token = request.args.get('request_token')
    
    if request_token:
        try:
            # Generate session
            data = kite.generate_session(request_token, api_secret=active_config.KITE_API_SECRET)
            access_token = data["access_token"]
            
            # Set the access token
            kite.set_access_token(access_token)
            
            # Save in session
            session['access_token'] = access_token
            
            # Save token to file
            save_token(access_token)
            
            flash('Login successful!', 'success')
            return redirect(url_for('index'))
        except Exception as e:
            logger.error(f"Login failed: {e}")
            flash(f'Login failed: {e}', 'danger')
            return redirect(url_for('index'))
    
    # Normal index page rendering
    access_token = session.get('access_token')
    if access_token:
        kite.set_access_token(access_token)
        return render_template('index.html', logged_in=True)
    else:
        return render_template('index.html', logged_in=False)

@app.route('/login')
def login():
    """Initiate the login process"""
    # Generate login URL
    login_url = kite.login_url()
    logger.info(f"Redirecting to Zerodha login: {login_url}")
    # Redirect to Zerodha login page
    return redirect(login_url)

@app.route('/callback')
def callback():
    """Handle the callback from Zerodha after login"""
    request_token = request.args.get('request_token')
    
    if not request_token:
        logger.warning("Login callback received without request token")
        flash('Login failed! No request token received.', 'danger')
        return redirect(url_for('index'))
    
    try:
        # Generate session
        data = kite.generate_session(request_token, api_secret=active_config.KITE_API_SECRET)
        access_token = data["access_token"]
        
        # Set the access token
        kite.set_access_token(access_token)
        
        # Save in session
        session['access_token'] = access_token
        
        # Save token to file
        save_token(access_token)
        
        logger.info("Login successful via callback")
        flash('Login successful!', 'success')
        return redirect(url_for('index'))
    except Exception as e:
        logger.error(f"Login failed in callback: {e}")
        flash(f'Login failed: {e}', 'danger')
        return redirect(url_for('index'))

@app.route('/holdings')
def holdings():
    """Display holdings with EMA analysis"""
    if not session.get('access_token'):
        logger.warning("Holdings page accessed without authentication")
        flash('Please login first!', 'warning')
        return redirect(url_for('index'))
    
    try:
        kite.set_access_token(session['access_token'])
        holdings_data = get_holdings_with_ema()
        
        if not holdings_data:
            # If no holdings, try to get positions instead
            logger.info("No holdings found, redirecting to positions")
            return redirect(url_for('positions'))
        
        # Calculate totals with safety checks
        try:
            # Calculate total investment with detailed error handling
            total_investment = 0
            for h in holdings_data:
                try:
                    avg_price = float(h.get('average_price', 0) or 0)  # Handle None or falsy values
                    quantity = float(h.get('quantity', 0) or 0)  # Handle None or falsy values
                    total_investment += avg_price * quantity
                except (TypeError, ValueError) as e:
                    logger.error(f"Error calculating investment for {h.get('tradingsymbol', 'unknown')}: {e}")
            
            # Calculate current value with detailed error handling
            total_current_value = 0
            for h in holdings_data:
                try:
                    last_price = float(h.get('last_price', 0) or 0)  # Handle None or falsy values
                    quantity = float(h.get('quantity', 0) or 0)  # Handle None or falsy values
                    total_current_value += last_price * quantity
                except (TypeError, ValueError) as e:
                    logger.error(f"Error calculating current value for {h.get('tradingsymbol', 'unknown')}: {e}")
            
            # Calculate P&L
            total_pnl = total_current_value - total_investment
            
            # Calculate P&L percentage with safety check
            total_pnl_percent = 0
            if total_investment and total_investment > 0:  # Check if it exists and is positive
                total_pnl_percent = (total_pnl / total_investment) * 100
            else:
                logger.warning("Total investment is zero or invalid, cannot calculate P&L percentage")
            
            logger.info(f"Calculated totals - Investment: {total_investment}, Current Value: {total_current_value}, P&L: {total_pnl}, P&L%: {total_pnl_percent}")
            
            return render_template(
                'holdings.html', 
                holdings=holdings_data,
                total_investment=total_investment,
                total_current_value=total_current_value,
                total_pnl=total_pnl,
                total_pnl_percent=total_pnl_percent
            )
        except Exception as calc_error:
            logger.error(f"Error calculating totals: {calc_error}")
            # Still show the holdings even if totals calculation fails
            return render_template(
                'holdings.html', 
                holdings=holdings_data,
                total_investment=0,
                total_current_value=0,
                total_pnl=0,
                total_pnl_percent=0
            )
    except Exception as e:
        logger.error(f"Error fetching holdings: {e}")
        flash(f'Error fetching holdings: {e}', 'danger')
        return redirect(url_for('positions'))

@app.route('/positions')
def positions():
    """Display current positions as an alternative to holdings"""
    if not session.get('access_token'):
        logger.warning("Positions page accessed without authentication")
        flash('Please login first!', 'warning')
        return redirect(url_for('index'))
    
    try:
        kite.set_access_token(session['access_token'])
        
        # Get API status information for troubleshooting
        api_status = "API Status Information:\n"
        
        try:
            profile = kite.profile()
            api_status += f"Logged in as: {profile.get('user_name', 'Unknown')}\n"
            api_status += f"User ID: {profile.get('user_id', 'Unknown')}\n"
            api_status += f"Email: {profile.get('email', 'Unknown')}\n"
            logger.info(f"Profile fetched for positions page: {profile.get('user_name', 'Unknown')}")
        except Exception as e:
            logger.error(f"Error fetching profile for positions page: {e}")
            api_status += f"Error fetching profile: {str(e)}\n"
        
        # Try to get positions
        try:
            positions_data = kite.positions()
            api_status += f"Positions API call successful\n"
            logger.info("Positions data fetched successfully")
            
            # Combine day and net positions
            all_positions = []
            
            if positions_data and 'day' in positions_data:
                day_positions = positions_data['day']
                api_status += f"Day positions: {len(day_positions)}\n"
                logger.info(f"Day positions: {len(day_positions)}")
                all_positions.extend(day_positions)
                
            if positions_data and 'net' in positions_data:
                net_positions = positions_data['net']
                api_status += f"Net positions: {len(net_positions)}\n"
                logger.info(f"Net positions: {len(net_positions)}")
                all_positions.extend(net_positions)
            
            if all_positions:
                return render_template('positions.html', positions=all_positions)
            else:
                api_status += "No positions found in the account\n"
                logger.info("No positions found in the account")
                
                # Try to get margins as a last resort
                try:
                    margins = kite.margins()
                    api_status += f"Available margin: {margins.get('equity', {}).get('available', {}).get('cash', 'Unknown')}\n"
                    logger.info(f"Available margin: {margins.get('equity', {}).get('available', {}).get('cash', 'Unknown')}")
                except Exception as e:
                    logger.error(f"Error fetching margins: {e}")
                    api_status += f"Error fetching margins: {str(e)}\n"
                
                return render_template('positions.html', positions=[], api_status=api_status)
                
        except Exception as e:
            logger.error(f"Error fetching positions: {e}")
            api_status += f"Error fetching positions: {str(e)}\n"
            return render_template('positions.html', positions=[], api_status=api_status)
            
    except Exception as e:
        logger.error(f"Error accessing Kite API for positions: {e}")
        flash(f'Error accessing Kite API: {e}', 'danger')
        return redirect(url_for('index'))

@app.route('/gtt', methods=['GET', 'POST'])
def gtt():
    """Place GTT orders based on EMA"""
    if not session.get('access_token'):
        logger.warning("GTT page accessed without authentication")
        flash('Please login first!', 'warning')
        return redirect(url_for('index'))
    
    kite.set_access_token(session['access_token'])
    
    if request.method == 'POST':
        ema_type = request.form.get('ema_type', 'EMA10')
        percentage = float(request.form.get('percentage', 2.0))
        
        logger.info(f"GTT order placement requested with {ema_type}, {percentage}%")
        
        try:
            # Get holdings with EMA data
            holdings_data = get_holdings_with_ema()
            results = []
            
            if not holdings_data:
                logger.warning("No holdings found for GTT order placement")
                flash('No holdings found to place GTT orders.', 'warning')
                return redirect(url_for('index'))
            
            for holding in holdings_data:
                symbol = holding['tradingsymbol']
                exchange = holding['exchange']
                quantity = holding['quantity']
                ltp = holding['last_price']
                
                # Get the EMA value based on the specified type
                ema_value = holding['ema10'] if ema_type == "EMA10" else holding['ema20']
                
                if not ema_value:
                    logger.info(f"Skipping {symbol}: No {ema_type} value available")
                    results.append({
                        'symbol': symbol,
                        'status': 'Skipped',
                        'message': f'No {ema_type} value available'
                    })
                    continue
                
                # Calculate trigger price
                trigger_price = ema_value * (1 - percentage/100)
                
                try:
                    # Place GTT order
                    trigger_id = place_gtt_order(
                        instrument_token=holding['instrument_token'],
                        tradingsymbol=symbol,
                        exchange=exchange,
                        last_price=ltp,
                        trigger_price=trigger_price,
                        quantity=quantity
                    )
                    
                    if trigger_id:
                        logger.info(f"GTT order placed successfully for {symbol}")
                        results.append({
                            'symbol': symbol,
                            'status': 'Success',
                            'message': f'GTT order placed with trigger ID: {trigger_id}',
                            'trigger_price': trigger_price,
                            'ema_value': ema_value,
                            'ltp': ltp
                        })
                    else:
                        logger.warning(f"Failed to place GTT order for {symbol}")
                        results.append({
                            'symbol': symbol,
                            'status': 'Failed',
                            'message': 'Failed to place GTT order'
                        })
                except Exception as e:
                    logger.error(f"Error placing GTT order for {symbol}: {e}")
                    results.append({
                        'symbol': symbol,
                        'status': 'Error',
                        'message': str(e)
                    })
            
            return render_template('gtt_results.html', results=results, ema_type=ema_type, percentage=percentage)
        
        except Exception as e:
            logger.error(f"Error placing GTT orders: {e}")
            flash(f'Error placing GTT orders: {e}', 'danger')
            return redirect(url_for('gtt'))
    
    return render_template('gtt.html')

@app.route('/logout')
def logout():
    """Log out by clearing the session"""
    session.clear()
    logger.info("User logged out")
    flash('You have been logged out!', 'info')
    return redirect(url_for('index'))

@app.errorhandler(404)
def page_not_found(e):
    """Handle 404 errors"""
    logger.warning(f"404 error: {request.path}")
    return render_template('404.html'), 404

@app.errorhandler(500)
def server_error(e):
    """Handle 500 errors"""
    logger.error(f"500 error: {str(e)}")
    return render_template('500.html'), 500

def save_token(access_token):
    """Save access token to file with expiry date (valid for 1 day)"""
    try:
        expiry = (datetime.datetime.now() + datetime.timedelta(days=1)).timestamp()
        token_data = {
            "access_token": access_token,
            "expiry": expiry
        }
        
        with open(active_config.TOKEN_FILE, "w") as f:
            json.dump(token_data, f)
        logger.info(f"Access token saved to {active_config.TOKEN_FILE}")
    except Exception as e:
        logger.error(f"Error saving token: {e}")

def load_token():
    """Load access token from file if it exists and is not expired"""
    try:
        if not os.path.exists(active_config.TOKEN_FILE):
            logger.info("No token file found")
            return None
            
        with open(active_config.TOKEN_FILE, "r") as f:
            token_data = json.load(f)
            
        # Check if token is expired
        if datetime.datetime.now().timestamp() > token_data.get("expiry", 0):
            logger.info("Token has expired")
            return None
            
        logger.info("Valid token loaded from file")
        return token_data.get("access_token")
    except Exception as e:
        logger.error(f"Error loading token: {e}")
        return None

if __name__ == '__main__':
    # Try to load token at startup
    access_token = load_token()
    if access_token:
        kite.set_access_token(access_token)
        logger.info("Access token loaded at startup")
    
    # Start the Flask app
    logger.info(f"Starting application on {active_config.HOST}:{active_config.PORT}")
    app.run(
        host=active_config.HOST,
        port=active_config.PORT,
        debug=active_config.DEBUG
    )