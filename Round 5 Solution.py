from datamodel import OrderDepth, TradingState, Order
import json
import numpy as np
POS_LIMIT = 10
PANELS = ['PANEL_1X2', 'PANEL_2X2', 'PANEL_1X4', 'PANEL_2X4', 'PANEL_4X4']
GENERAL_PRODUCTS = [
    'GALAXY_SOUNDS_DARK_MATTER', 'GALAXY_SOUNDS_BLACK_HOLES', 'GALAXY_SOUNDS_PLANETARY_RINGS', 'GALAXY_SOUNDS_SOLAR_WINDS', 'GALAXY_SOUNDS_SOLAR_FLAMES',
    'SLEEP_POD_SUEDE', 'SLEEP_POD_LAMB_WOOL', 'SLEEP_POD_POLYESTER', 'SLEEP_POD_NYLON', 'SLEEP_POD_COTTON',
    'MICROCHIP_CIRCLE', 'MICROCHIP_OVAL', 'MICROCHIP_SQUARE', 'MICROCHIP_RECTANGLE', 'MICROCHIP_TRIANGLE',
    'PEBBLES_XS', 'PEBBLES_S', 'PEBBLES_M', 'PEBBLES_L', 'PEBBLES_XL',
    'ROBOT_VACUUMING', 'ROBOT_MOPPING', 'ROBOT_DISHES', 'ROBOT_LAUNDRY', 'ROBOT_IRONING',
    'UV_VISOR_YELLOW', 'UV_VISOR_AMBER', 'UV_VISOR_ORANGE', 'UV_VISOR_RED', 'UV_VISOR_MAGENTA',
    'TRANSLATOR_SPACE_GRAY', 'TRANSLATOR_ASTRO_BLACK', 'TRANSLATOR_ECLIPSE_CHARCOAL', 'TRANSLATOR_GRAPHITE_MIST', 'TRANSLATOR_VOID_BLUE',
    'OXYGEN_SHAKE_MORNING_BREATH', 'OXYGEN_SHAKE_EVENING_BREATH', 'OXYGEN_SHAKE_MINT', 'OXYGEN_SHAKE_CHOCOLATE', 'OXYGEN_SHAKE_GARLIC',
    'SNACKPACK_CHOCOLATE', 'SNACKPACK_VANILLA', 'SNACKPACK_PISTACHIO', 'SNACKPACK_STRAWBERRY', 'SNACKPACK_RASPBERRY'
]
POS_LIMITS = {symbol: POS_LIMIT for symbol in PANELS + GENERAL_PRODUCTS}
class ProductTrader:
    def __init__(self, name, state, prints, new_trader_data, product_group=None):
        self.orders = []
        self.name = name
        self.state = state
        self.prints = prints
        self.new_trader_data = new_trader_data
        self.product_group = name if product_group is None else product_group
        self.last_traderData = self.get_last_traderData()
        self.position_limit = POS_LIMITS.get(self.name, 0)
        self.initial_position = self.state.position.get(self.name, 0)
        self.expected_position = self.initial_position
        self.mkt_buy_orders, self.mkt_sell_orders = self.get_order_depth()
        self.bid_wall, self.wall_mid, self.ask_wall = self.get_walls()
        self.best_bid, self.best_ask = self.get_best_bid_ask()
        self.max_allowed_buy_volume, self.max_allowed_sell_volume = self.get_max_allowed_volume()
        self.total_mkt_buy_volume, self.total_mkt_sell_volume = self.get_total_market_buy_sell_volume()
    def get_last_traderData(self):
        last_traderData = {}
        try:
            if self.state.traderData != '':
                last_traderData = json.loads(self.state.traderData)
        except: 
            self.log("ERROR", 'td')
        return last_traderData
    def get_best_bid_ask(self):
        best_bid = best_ask = None
        try:
            if len(self.mkt_buy_orders) > 0: best_bid = max(self.mkt_buy_orders.keys())
            if len(self.mkt_sell_orders) > 0: best_ask = min(self.mkt_sell_orders.keys())
        except: pass
        return best_bid, best_ask
    def get_walls(self):
        bid_wall = wall_mid = ask_wall = None
        try: bid_wall = min([x for x,_ in self.mkt_buy_orders.items()])
        except: pass
        try: ask_wall = max([x for x,_ in self.mkt_sell_orders.items()])
        except: pass
        try: wall_mid = (bid_wall + ask_wall) / 2
        except: pass
        return bid_wall, wall_mid, ask_wall
    def get_total_market_buy_sell_volume(self):
        market_bid_volume = market_ask_volume = 0
        try:
            market_bid_volume = sum([v for p, v in self.mkt_buy_orders.items()])
            market_ask_volume = sum([v for p, v in self.mkt_sell_orders.items()])
        except: pass
        return market_bid_volume, market_ask_volume
    def get_max_allowed_volume(self):
        max_allowed_buy_volume = self.position_limit - self.initial_position
        max_allowed_sell_volume = self.position_limit + self.initial_position
        return max_allowed_buy_volume, max_allowed_sell_volume
    def get_order_depth(self):
        buy_orders, sell_orders = {}, {}
        try: order_depth: OrderDepth = self.state.order_depths[self.name]
        except: return buy_orders, sell_orders
        try: buy_orders = {bp: abs(bv) for bp, bv in sorted(order_depth.buy_orders.items(), key=lambda x: x[0], reverse=True)}
        except: pass
        try: sell_orders = {sp: abs(sv) for sp, sv in sorted(order_depth.sell_orders.items(), key=lambda x: x[0])}
        except: pass
        return buy_orders, sell_orders
    def bid(self, price, volume, logging=True):
        abs_volume = min(abs(int(volume)), self.max_allowed_buy_volume)
        if abs_volume > 0:
            order = Order(self.name, int(price), abs_volume)
            if logging: self.log("BUYO", {"p":price, "s":self.name, "v":int(volume)}, product_group='ORDERS')
            self.max_allowed_buy_volume -= abs_volume
            self.orders.append(order)
    def ask(self, price, volume, logging=True):
        abs_volume = min(abs(int(volume)), self.max_allowed_sell_volume)
        if abs_volume > 0:
            order = Order(self.name, int(price), -abs_volume)
            if logging: self.log("SELLO", {"p":price, "s":self.name, "v":int(volume)}, product_group='ORDERS')
            self.max_allowed_sell_volume -= abs_volume
            self.orders.append(order)
    def log(self, kind, message, product_group=None):
        if product_group is None: product_group = self.product_group
        if product_group == 'ORDERS':
            group = self.prints.get(product_group, [])
            group.append({kind: message})
        else:
            group = self.prints.get(product_group, {})
            group[kind] = message
        self.prints[product_group] = group
    def get_orders(self):
        return {}
class MarketMakerTrader(ProductTrader):
    def __init__(self, symbol, state, prints, new_trader_data):
        super().__init__(symbol, state, prints, new_trader_data)
    def get_orders(self):
        if self.wall_mid is not None:
            for sp, sv in self.mkt_sell_orders.items():
                if sp <= self.wall_mid - 1:
                    self.bid(sp, sv, logging=False)
                elif sp <= self.wall_mid and self.initial_position < 0:
                        volume = min(sv, abs(self.initial_position))
                        self.bid(sp, volume, logging=False)
            for bp, bv in self.mkt_buy_orders.items():
                if bp >= self.wall_mid + 1:
                    self.ask(bp, bv, logging=False)
                elif bp >= self.wall_mid and self.initial_position > 0:
                        volume = min(bv, self.initial_position)
                        self.ask(bp, volume, logging=False)
            if self.bid_wall and self.ask_wall:
                bid_price = int(self.bid_wall + 1)
                ask_price = int(self.ask_wall - 1)
                for bp, bv in self.mkt_buy_orders.items():
                    overbidding_price = bp + 1
                    if bv > 1 and overbidding_price < self.wall_mid:
                        bid_price = max(bid_price, overbidding_price)
                        break
                    elif bp < self.wall_mid:
                        bid_price = max(bid_price, bp)
                        break
                for sp, sv in self.mkt_sell_orders.items():
                    underbidding_price = sp - 1
                    if sv > 1 and underbidding_price > self.wall_mid:
                        ask_price = min(ask_price, underbidding_price)
                        break
                    elif sp > self.wall_mid:
                        ask_price = min(ask_price, sp)
                        break
                self.bid(bid_price, self.max_allowed_buy_volume)
                self.ask(ask_price, self.max_allowed_sell_volume)
        return {self.name: self.orders}
class PanelArbitrageTrader:
    def __init__(self, state, prints, new_trader_data):
        self.panels = {p: ProductTrader(p, state, prints, new_trader_data, product_group='PANEL') for p in PANELS}
        self.state = state
        self.threshold = 1.0
    def get_orders(self):
        out = {}
        p2x2 = self.panels['PANEL_2X2']
        p2x4 = self.panels['PANEL_2X4']
        p4x4 = self.panels['PANEL_4X4']
        if p4x4.wall_mid and p2x4.wall_mid:
            spread_2x4 = p4x4.wall_mid - (2 * p2x4.wall_mid)
            if spread_2x4 > self.threshold:
                p4x4.ask(p4x4.bid_wall, 1)
                p2x4.bid(p2x4.ask_wall, 2)
            elif spread_2x4 < -self.threshold:
                p4x4.bid(p4x4.ask_wall, 1)
                p2x4.ask(p2x4.bid_wall, 2)
        if p4x4.wall_mid and p2x2.wall_mid:
            spread_2x2 = p4x4.wall_mid - (4 * p2x2.wall_mid)
            if spread_2x2 > self.threshold:
                p4x4.ask(p4x4.bid_wall, 1)
                p2x2.bid(p2x2.ask_wall, 4)
            elif spread_2x2 < -self.threshold:
                p4x4.bid(p4x4.ask_wall, 1)
                p2x2.ask(p2x2.bid_wall, 4)
        for p_name, trader in self.panels.items():
            if len(trader.orders) > 0:
                out[p_name] = trader.orders
        return out
class Trader:
    def bid(self):
        return 15
    def run(self, state: TradingState):
        result: dict[str, list[Order]] = {}
        new_trader_data = {}
        prints = {
            "GENERAL": {
                "TIMESTAMP": state.timestamp,
                "POSITIONS": state.position
            },
        }
        panel_trader = PanelArbitrageTrader(state, prints, new_trader_data)
        result.update(panel_trader.get_orders())
        for symbol in GENERAL_PRODUCTS:
            if symbol in state.order_depths:
                try:
                    trader = MarketMakerTrader(symbol, state, prints, new_trader_data)
                    orders = trader.get_orders()
                    if symbol not in result and symbol in orders:
                        result[symbol] = orders[symbol]
                except Exception as e:
                    pass
        try: 
            final_trader_data = json.dumps(new_trader_data)
        except: 
            final_trader_data = ''
        return result, 0, final_trader_data