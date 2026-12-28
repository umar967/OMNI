// Read only the currently rendered main region. No events, input values or page mutations.
({target, flight, allowed, cart, video}) => {
  const root = document.querySelector('main,[role=main]') || document.body;
  const visible = el => {
    if (!el || el.closest('[hidden],[inert],[aria-hidden=true]') ||
        !el.checkVisibility({opacityProperty:true, visibilityProperty:true})) return false;
    const b = el.getBoundingClientRect();
    return b.width > 0 && b.height > 0 && b.top >= 0 && b.left >= 0 &&
      b.right <= innerWidth && b.bottom <= innerHeight;
  };
  const lines = new Set(allowed.split('\n').map(x => x.trim()));
  const text = el => {
    if (!visible(el)) return '';
    const s = el.innerText.trim();
    return s.length <= 240 && lines.has(s) ? s : '';
  };
  const single = (parent, selector) => {
    const nodes = [...parent.querySelectorAll(selector)].filter(visible);
    return nodes.length === 1 ? text(nodes[0]) : '';
  };
  const cards = [...root.querySelectorAll(flight ?
    '[data-flight-id],.flight-card,.flight-result' :
    '[itemtype$="/Product"],[data-product-id],[data-product],.product-card,.product-item,.product')]
    .filter(el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden');
  const offers = cards.filter(visible).slice(0, 40).map(el => ({
    name:single(el,'h2,h3,h4,[itemprop=name],.product-title,.flight-number'),
    price:single(el,'[itemprop=price],[data-price],.price,.product-price,.fare'),
    selected:!!target && el.contains(target)
  }));
  const extra = {};
  if (cart) {
    const panels = [...root.querySelectorAll('#cart,[data-cart],.cart-drawer,[aria-label="Shopping cart"]')].filter(visible);
    if (panels.length === 1 && !panels[0].closest('[aria-busy=true]')) {
      const panel = panels[0];
      const rows = [...panel.querySelectorAll('.cart-item,[data-cart-item],.item')];
      if (!rows.length && /^(?:your )?(?:shopping )?cart is empty[.!]?$/i.test(text(panel)))
        extra.cart = {empty:text(panel)};
      if (rows.length === 1 && visible(rows[0]) && !panel.innerText.toLowerCase().includes('cart is empty'))
        extra.cart = {name:single(rows[0], 'h2,h3,[itemprop=name],.product-name'),
          quantity:single(rows[0], 'output,[data-quantity],.quantity')};
    }
  }
  if (video) {
    const players = [...root.querySelectorAll('video')].filter(visible);
    if (players.length===1 && players[0].paused) extra.paused = true;
  }
  return {...extra,url:location.href,heading:single(root,'h1'),offers,
    complete:cards.length===offers.length && !root.matches('[aria-busy=true]') && !root.querySelector('[aria-busy=true]'),
    details:[...root.querySelectorAll('p,aside,[role=status],li,dd,.price,.fare,[itemprop=price]')].slice(0,80)
      .filter(el => visible(el) && !el.closest('nav,footer,form,[role=alert]'))
      .flatMap(el => el.innerText.split('\n').slice(0,12).map(s => s.trim()))
      .filter(s => s && s.length <= 240 && lines.has(s))};
}
