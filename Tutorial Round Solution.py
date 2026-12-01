import json
import collections
from datamodel import OrderDepth, TradingState, Order
from typing import List
POSITION_LIMITS = {
    'EMERALDS': 80,
    'TOMATOES': 80
}
class Trader:
    def run(self, state: TradingState):
        try:
            persistent_state = json.loads(state.traderData) if state.traderData else {}
        except:
            persistent_state = {}
        result = {}
        conversions = 0
        for product in state.order_depths:
            order_depth: OrderDepth = state.order_depths[product]
            current_position = state.position.get(product, 0)
            limit = POSITION_LIMITS[product]
            max_buy = limit - current_position
            max_sell = current_position + limit
            orders: List[Order] = []
            sell_orders = dict(sorted(order_depth.sell_orders.items()))
            buy_orders = dict(sorted(order_depth.buy_orders.items(), reverse=True))
            best_ask = min(sell_orders.keys()) if sell_orders else None
            best_bid = max(buy_orders.keys()) if buy_orders else None
            if product == 'EMERALDS':
                fair_value = 10000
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
                skew = current_position / 80
                spread = 2
                bid_price = int(fair_value - spread - skew * 4)
                ask_price = int(fair_value + spread - skew * 4)
                base_size = 40
                inventory_ratio = abs(current_position) / 80
                quote_size = int(base_size * (1 - inventory_ratio))
                quote_size = max(5, quote_size)
                if max_buy > 0:
                    orders.append(Order(product, bid_price, min(quote_size, max_buy)))
                if max_sell > 0:
                    orders.append(Order(product, ask_price, -min(quote_size, max_sell)))
            elif product == 'TOMATOES' and best_bid and best_ask:
                mid = (best_bid + best_ask) / 2
                alpha = 0.4
                if 'ema' not in persistent_state:
                    persistent_state['ema'] = mid
                else:
                    persistent_state['ema'] = alpha * mid + (1 - alpha) * persistent_state['ema']
                fair_value = persistent_state['ema']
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
                market_spread = best_ask - best_bid
                spread = max(1, market_spread // 2)
                skew = current_position / 80
                bid_price = int(fair_value - spread - skew * 3)
                ask_price = int(fair_value + spread - skew * 3)
                base_size = 38
                inventory_ratio = abs(current_position) / 80
                quote_size = int(base_size * (1 - inventory_ratio))
                quote_size = max(5, quote_size)
                if max_buy > 0:
                    orders.append(Order(product, bid_price, min(quote_size, max_buy)))
                if max_sell > 0:
                    orders.append(Order(product, ask_price, -min(quote_size, max_sell)))
            result[product] = orders
        traderData = json.dumps(persistent_state)
        return result, conversions, traderData