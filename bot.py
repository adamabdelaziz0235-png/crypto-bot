import ccxt
import pandas as pd
import numpy as np
import logging

# إعداد سجل تتبع الأخطاء والعمليات
logging.basicConfig(filename='bot_activity.log', level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s')

def get_exchange():
    # استبدل مفاتيحك هنا بحذر
    exchange = ccxt.binance({
        'apiKey': 'x91N0Mni4RKHY3G2nsDKyhvzkPHkfyp7YRdG8OrOrTqi3v0kjzXlLlWAYzzBkP05',
        'secret': 'JFcnquNV3kvZAit1sioAzy8t7IOoat8mAIzs4XB8RJsfXcZqLrRtjpd2kF10OuT',
        'enableRateLimit': True,
        'options': {'defaultType': 'spot'}
    })
    # مزامنة الوقت تلقائياً لتفادي أخطاء التوقيع
    exchange.options['adjustForTimeDifference'] = True
    return exchange

def analyze_and_execute_trades():
    try:
        exchange = get_exchange()
        exchange.load_markets()
        
        # 1. التحقق من رصيد USDT المتاح في المحفظة
        balance = exchange.fetch_balance()
        usdt_free = balance['free'].get('USDT', 0)
        
        print(f"\n رصيد USDT المتاح للتداول: {usdt_free:.2f}")
        
        if usdt_free < 10:
            print("رصيد الـ USDT المتاح أقل من 10، لا يمكن فتح صفقات جديدة.")
            return

        # تقسيم رأس المال المتاح على 4 صفقات
        capital_per_trade = usdt_free / 4

        # اختيار الأزواج الفورية المرتبطة بـ USDT
        symbols = [s for s in exchange.symbols if s.endswith('/USDT') and 'UP/' not in s and 'DOWN/' not in s]
        market_data = []
        
        print("\n--- جاري تحليل السوق الفوري (فريم 15 دقيقة) وتنفيذ الأوامر الحدية ---")
        
        # تحليل أول 30 عملة
        for symbol in symbols[:30]:
            try:
                ohlcv = exchange.fetch_ohlcv(symbol, timeframe='15m', limit=24)
                if len(ohlcv) < 24: continue
                df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                
                # حساب التقلب (ATR)
                df['tr'] = np.maximum(df['high'] - df['low'], 
                                      np.maximum(abs(df['high'] - df['close'].shift()), 
                                                 abs(df['low'] - df['close'].shift())))
                atr = df['tr'].rolling(14).mean().iloc[-1]
                current_price = df['close'].iloc[-1]
                volume = df['volume'].mean()
                
                market_data.append({'symbol': symbol, 'price': current_price, 'atr': atr, 'score': volume * current_price})
            except: continue
                
        # ترتيب العملات الأنشط
        market_data = sorted(market_data, key=lambda x: x['score'], reverse=True)
        
        print(f"{'العملة':<15} | {'الدخول الحدّي':<12} | {'الكمية':<10} | {'الحالة':<10}")
        print("-" * 55)
        
        # اختيار أفضل 4 عملات للتداول
        for item in market_data[:4]:
            symbol = item['symbol']
            current_price = item['price']
            
            # تحديد سعر الدخول الحدّي أقل بقليل من السعر الحالي (أمر شراء معلق)
            limit_entry = current_price * 0.995 # أقل بـ 0.5% من السعر الحالي
            
            # حساب الكمية المطلوبة للشراء بناءً على رأس المال المخصص لكل صفقة
            amount = (capital_per_trade * 0.99) / limit_entry
            
            try:
                # تنفيذ أمر الشراء الحدّي الفعلي (Limit Buy Order)
                order = exchange.create_limit_buy_order(symbol, amount, limit_entry)
                print(f"{symbol:<15} | {limit_entry:<12.5f} | {amount:<10.4f} | تم إرسال الأمر")
                logging.info(f"تم تنفيذ أمر شراء حدي: {symbol} بسعر {limit_entry}")
                
            except Exception as order_error:
                print(f"{symbol:<15} | فشل التنفيذ: {order_error}")
                logging.error(f"خطأ تنفيذ أمر {symbol}: {order_error}")
                
    except Exception as e:
        print(f"حدث خطأ عام: {e}")
        logging.error(f"خطأ عام: {e}")

if __name__ == "__main__":
    analyze_and_execute_trades()
