import json
import math
from datamodel import OrderDepth, TradingState, Order
from typing import List, Dict
def norm_cdf(x: float) -> float:
    return (1.0 + math.erf(x / math.sqrt(2.0))) / 2.0
def bs_call(S: float, K: float, T: float, r: float, sigma: float) -> float:
    if T <= 0.0 or sigma <= 0.0 or S <= 0.0:
        return max(0.0, S - K)
    d1 = (math.log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    return S * norm_cdf(d1) - K * math.exp(-r * T) * norm_cdf(d2)
class Trader:
    def run(self, state: TradingState):
        result = {}
        conversions = 0
        try:
            persist = json.loads(state.traderData) if state.traderData else {}
        except Exception:
            persist = {}
        if 'mark_flow' not in persist:
            persist['mark_flow'] = {}
        flow_imbalance = {}
        for product, trades in state.market_trades.items():
            if product not in persist['mark_flow']:
                persist['mark_flow'][product] = {}
            product_imbalance = 0
            for trade in trades:
                if trade.buyer and "Mark" in trade.buyer:
                    persist['mark_flow'][product][trade.buyer] = persist['mark_flow'][product].get(trade.buyer, 0) + trade.quantity
                    product_imbalance += trade.quantity
                if trade.seller and "Mark" in trade.seller:
                    persist['mark_flow'][product][trade.seller] = persist['mark_flow'][product].get(trade.seller, 0) - trade.quantity
                    product_imbalance -= trade.quantity
            for mark in list(persist['mark_flow'][product].keys()):
                persist['mark_flow'][product][mark] *= 0.95
                if abs(persist['mark_flow'][product][mark]) < 1:
                    del persist['mark_flow'][product][mark]
            flow_imbalance[product] = product_imbalance
        TTE_days = 5.0 - (state.timestamp / 1_000_000.0)
        TTE_years = max(0.0001, TTE_days / 252.0)
        IMPLIED_VOL = 0.11
        vf_depth = state.order_depths.get('VELVETFRUIT_EXTRACT')
        vf_mid = None
        if vf_depth and vf_depth.buy_orders and vf_depth.sell_orders:
            vf_mid = (max(vf_depth.buy_orders.keys()) + min(vf_depth.sell_orders.keys())) / 2.0
        if vf_mid:
            alpha = 0.1
            persist['ema_vf'] = alpha * vf_mid + (1 - alpha) * persist.get('ema_vf', vf_mid)
        ema_vf = persist.get('ema_vf', 5250.0)
        for product in state.order_depths:
            depth = state.order_depths[product]
            pos = state.position.get(product, 0)
            limit = 300 if product.startswith('VEV_') else 200
            max_buy = limit - pos
            max_sell = limit + pos
            buy_orders = {bp: abs(bv) for bp, bv in sorted(depth.buy_orders.items(), key=lambda x: x[0], reverse=True)}
            sell_orders = {sp: abs(sv) for sp, sv in sorted(depth.sell_orders.items(), key=lambda x: x[0])}
            best_bid = max(buy_orders.keys()) if buy_orders else None
            best_ask = min(sell_orders.keys()) if sell_orders else None
            if not best_bid or not best_ask:
                continue
            mid_price = (best_bid + best_ask) / 2.0
            market_spread = best_ask - best_bid
            fair_value = mid_price
            if product in ['HYDROGEL_PACK', 'VELVETFRUIT_EXTRACT']:
                key = f'ema_{product}'
                persist[key] = 0.4 * mid_price + 0.6 * persist.get(key, mid_price)
                fair_value = persist[key]
            elif product.startswith('VEV_'):
                strike = float(product.split('_')[1])
                fair_value = bs_call(ema_vf, strike, TTE_years, 0.0, IMPLIED_VOL)
            current_imbalance = flow_imbalance.get(product, 0)
            momentum_shift = (current_imbalance / limit) * market_spread * 0.8
            fair_value += momentum_shift
            inventory_ratio = pos / limit
            skew = inventory_ratio * (market_spread * 0.3) 
            reservation_price = fair_value - skew
            our_half_spread = max(1.0, (market_spread / 2.0) - 0.5) 
            my_bid = int(round(reservation_price - our_half_spread))
            my_ask = int(round(reservation_price + our_half_spread))
            if my_bid >= my_ask:
                my_bid = my_ask - 1
            orders: List[Order] = []
            arb_threshold = 2.5
            for ask, vol in sell_orders.items():
                if ask < (reservation_price - arb_threshold) and max_buy > 0:
                    size = min(abs(vol), max_buy)
                    orders.append(Order(product, ask, size))
                    max_buy -= size
            for bid, vol in buy_orders.items():
                if bid > (reservation_price + arb_threshold) and max_sell > 0:
                    size = min(vol, max_sell)
                    orders.append(Order(product, bid, -size))
                    max_sell -= size
            if max_buy > 0:
                orders.append(Order(product, my_bid, max_buy))
            if max_sell > 0:
                orders.append(Order(product, my_ask, -max_sell))
            result[product] = orders
        return result, conversions, json.dumps(persist)