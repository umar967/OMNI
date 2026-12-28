"""Synthetic staging pages, served only by the isolated M9 benchmark."""
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit

STYLE = """<!doctype html><meta charset=utf-8><style>
body{font:19px/1.55 system-ui;background:#f5f6fa;color:#203545;margin:0}
header{background:#173c4e;color:white;padding:18px 10%;font-weight:bold}
main{width:80%;max-width:960px;margin:42px auto}section{display:flex;gap:24px}
article,aside{background:white;border:1px solid #d6e0e6;padding:22px;border-radius:12px;flex:1}
button,a{display:inline-block;color:white;background:#14665f;border:0;padding:12px 20px;
border-radius:7px;cursor:pointer;font:inherit;text-decoration:none}
.price,.fare{font-weight:bold;font-size:24px}small{color:#4c6475}</style>"""

SHOP = """<h1>Trail packs</h1><p>Day trips and overnight gear · free returns within 30 days</p>
<button onclick="document.querySelector('#ridge').hidden=true;this.innerText='Under $50 applied'">Price range under $50</button>
<section><article class="product-card"><h2>Summit Pack</h2><span class="price">$42</span>
<p>18 L · Moss green</p><a href="/products/summit">View details</a></article>
<article class="product-card" id="ridge"><h2>Ridge Pack</h2><span class="price">$76</span>
<p>30 L · Navy</p><a href="/products/ridge">View Ridge details</a></article></section>"""
DETAIL = """<h1>Summit Pack</h1><aside>18 L · Moss green · $42
<p>Includes a rain cover and a removable waist strap.</p>
<button onclick="location.href='/cart'">Add to cart</button></aside>"""
CART = """<h1>Your cart</h1><section id="cart"><article class="item"><h2>Summit Pack</h2>
Quantity <output>1</output> · $42</article></section><p role="status">Cart updated</p>"""
FLIGHTS = """<h1>Flights to Oslo</h1><p>Copenhagen to Oslo · One way · Saturday</p>
<section><article class="flight-card"><h2>North 103</h2>08:10 – 09:20
<p class="fare">USD 92</p><a href="/fare">View economy fare</a></article>
<article class="flight-card"><h2>North 207</h2>15:10 – 16:20
<p class="fare">USD 145</p><a href="/flex">View flexible fare</a></article></section>"""
HELP = """<h1>How can we help?</h1><nav><a href="/returns">Returns and refunds</a></nav>
<p>Delivery times · Membership · Store locations</p>"""
PAGES = {
    '/inline': """<h1>Summit Pack</h1><p>18 L · Moss green · $42</p>
        <button onclick="addPack()">Add to cart</button><h2>Your cart</h2>
        <section id="cart"><p class="empty">Your cart is empty</p></section>
        <p role="status">Ready</p><script>
        function addPack() {
          document.querySelector('#cart').innerHTML =
            '<article class="item"><h2>Summit Pack</h2>Quantity <output>1</output> · $42</article>';
          document.querySelector('[role=status]').innerText = 'Cart updated';
        }</script>""",
    '/shop': SHOP, '/products/summit': DETAIL,
    '/products/ridge': '<h1>Ridge Pack</h1><p>30 L · Navy · $76</p>',
    '/cart': CART, '/broken': DETAIL.replace('/cart','/wrong-cart'),
    '/wrong-cart': CART.replace('Summit Pack','Ridge Pack'),
    '/flights': FLIGHTS, '/fare': '<h1>North 103</h1><aside>Economy · USD 92 including taxes. Carry-on included.</aside>',
    '/flex': '<h1>North 207</h1><aside>Flexible · USD 145 including taxes.</aside>',
    '/help': HELP, '/returns': '<h1>Returns and refunds</h1><a href="/refunds">Refund timing</a>',
    '/refunds': '<h1>Refund timing</h1><aside>Allow five business days after inspection.</aside>',
}


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path not in PAGES:
            self.send_error(404)
            return
        brand = ('North Air' if path in ('/flights','/fare','/flex') else
                 'Harbor Help' if path in ('/help','/returns','/refunds') else 'Ramble Outdoors')
        body = f'{STYLE}<title>{brand}</title><header>{brand}</header><main>{PAGES[path]}</main>'
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self,*args):
        pass
