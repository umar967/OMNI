// Read only the currently rendered main region. No events, input values or page mutations.
({target, flight, allowed, cart, video}) => {
  const visible = el => {
    if (!el || el.closest('[hidden],[inert],[aria-hidden=true]') ||
        !el.checkVisibility({opacityProperty:true, visibilityProperty:true})) return false;
    const b = el.getBoundingClientRect();
    return b.width > 0 && b.height > 0 && b.top >= 0 && b.left >= 0 &&
      b.right <= innerWidth && b.bottom <= innerHeight;
  };
  const dialogs = [...document.querySelectorAll('dialog[open],[role=dialog][aria-modal=true]')]
    .filter(el => el.getClientRects().length);
  if (dialogs.length > 1 || (dialogs.length && !visible(dialogs[0]))) return null;
  const root = dialogs[0] || document.querySelector('main,[role=main]') || document.body;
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
    '[itemtype$="/Product"],[data-product-id],[data-product],.product-card,.product-item,.product,tbody tr:has([data-price])')]
    .filter(el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden');
  const currentPrice = el => {
    const prices = [...el.querySelectorAll('[itemprop=price],[data-price],.price,.product-price,.fare')].filter(visible);
    if (prices.length !== 1) return '';
    const node = prices[0];
    if (!node.querySelector('s,del')) return text(node);
    const current = [...node.childNodes].filter(n=>n.nodeType===3 && n.textContent.trim());
    if (current.length !== 1 || node.querySelector(':scope > :not(s,del)')) return '';
    const amount = current[0].textContent.trim();
    return lines.has(amount) ? amount : '';
  };
  const offers = cards.filter(visible).slice(0, 40).map(el => ({
    name:single(el,'h2,h3,h4,[itemprop=name],.product-title,.product-name,.flight-number,th[scope=row]'),
    price:currentPrice(el),
    selected:!!target && el.contains(target)
  }));
  const extra = {dialog:!!dialogs.length, busy:!!(root.closest('[aria-busy=true]') || root.querySelector('[aria-busy=true]'))};
  if (cart) {
    const panels = [...root.querySelectorAll('#cart,[data-cart],.cart-drawer,[aria-label="Shopping cart" i],[aria-label="Shopping bag" i],[aria-label="Shopping basket" i]')].filter(visible);
    if (panels.length === 1 && !panels[0].closest('[aria-busy=true]')) {
      const panel = panels[0];
      const rows = [...panel.querySelectorAll('.cart-item,[data-cart-item],.item,.basket-item,.bag-item')];
      if (!rows.length && /^(?:your )?(?:shopping )?(cart|bag|basket) is empty[.!]?$/i.test(text(panel)))
        extra.cart = {empty:text(panel)};
      if (rows.length === 1 && visible(rows[0]) && !/\bis empty\b/i.test(panel.innerText))
        extra.cart = {name:single(rows[0], 'h2,h3,[itemprop=name],.product-name'),
          quantity:single(rows[0], 'output,[data-quantity],.quantity')};
    }
  }
  if (video) {
    const players = [...root.querySelectorAll('video')].filter(visible);
    if (players.length===1 && players[0].paused) extra.paused = true;
  }
  return {...extra,url:location.href,heading:single(root,dialogs.length ? 'h1,h2,[role=heading]' : 'h1'),offers,
    complete:cards.length===offers.length && !root.matches('[aria-busy=true]') && !root.querySelector('[aria-busy=true]'),
    details:[...root.querySelectorAll('p,aside,[role=status],li,dd,.price,.fare,[itemprop=price],.product-price,strong')].slice(0,80)
      .filter(el => visible(el) && !el.closest('nav,footer,form,[role=alert]'))
      .flatMap(el => el.innerText.split('\n').slice(0,12).map(s => s.trim()))
      .filter(s => s && s.length <= 240 && lines.has(s))};
}
