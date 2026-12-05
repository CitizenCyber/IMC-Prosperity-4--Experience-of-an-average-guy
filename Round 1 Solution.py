import json
from datamodel import OrderDepth, TradingState, Order
from typing import List
POSITION_LIMITS = {
    'ASH_COATED_OSMIUM': 80,
    'INTARIAN_PEPPER_ROOT': 80 
}
class Trader:
    def run(self, state: TradingState):
        try:
            persistent_state = json.loads(state.traderData) if state.traderData else {}
        except Exception:
            persistent_state = {}
        result = {}
        conversions = 0
        for product in state.order_depths:
            order_depth: OrderDepth = state.order_depths[product]
            current_position = state.position.get(product, 0)
            limit = POSITION_LIMITS.get(product, 80)
            max_buy = limit - current_position
            max_sell = current_position + limit
            orders: List[Order] = []
            sell_orders = dict(sorted(order_depth.sell_orders.items()))
            buy_orders = dict(sorted(order_depth.buy_orders.items(), reverse=True))
            best_ask = min(sell_orders.keys()) if sell_orders else None
            best_bid = max(buy_orders.keys()) if buy_orders else None
            if not best_bid or not best_ask:
                continue
            mid_price = (best_bid + best_ask) / 2
            market_spread = best_ask - best_bid
            spread = int(round(market_spread * 0.4))
            if product == 'INTARIAN_PEPPER_ROOT':
                alpha = 0.65
                skew_mult = 1
                if 'ema_pepper' not in persistent_state:
                    persistent_state['ema_pepper'] = mid_price
                else:
                    persistent_state['ema_pepper'] = alpha * mid_price + (1 - alpha) * persistent_state['ema_pepper']
                fair_value = persistent_state['ema_pepper']
            elif product == 'ASH_COATED_OSMIUM':
                alpha = 0.35
                skew_mult = 1
                if 'ema_osmium' not in persistent_state:
                    persistent_state['ema_osmium'] = mid_price
                else:
                    persistent_state['ema_osmium'] = alpha * mid_price + (1 - alpha) * persistent_state['ema_osmium']
                fair_value = persistent_state['ema_osmium']
            else:
                continue
            for ask, vol in sell_orders.items():
                if ask < fair_value and max_buy > 0:
                    size = min(abs(vol), max_buy)
                    orders.append(Order(product, ask, size))
                    max_buy -= size
            for bid, vol in buy_orders.items():
                if bid > fair_value and max_sell > 0:
                    size = min(vol, max_sell)
                    orders.append(Order(product, bid, -size))
                    max_sell -= size
            inventory_ratio = current_position / limit
            skew = inventory_ratio * skew_mult
            bid_price = int(round(fair_value - spread - skew))
            ask_price = int(round(fair_value + spread - skew))
            if bid_price >= ask_price:
                bid_price = ask_price - 1
            if max_buy > 0:
                orders.append(Order(product, bid_price, max_buy))
            if max_sell > 0:
                orders.append(Order(product, ask_price, -max_sell))
            result[product] = orders
        traderData = json.dumps(persistent_state)
        return result, conversions, traderData