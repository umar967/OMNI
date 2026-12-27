// A single pass over rendered elements, including those below the fold.
// Return counts only. No site strings, input values, selectors or handles leave the page.
() => {
  const counts = {};
  const bump = key => { counts[key] = (counts[key] || 0) + 1; };
  const visible = el => {
    if (!el || el.closest('[hidden],[inert],[aria-hidden="true"],[aria-disabled="true"]') ||
        el.matches(':disabled') || !el.getClientRects().length) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 &&
      el.checkVisibility({opacityProperty:true, visibilityProperty:true, contentVisibilityAuto:false});
  };
  const product = '[itemtype$="/Product"],[data-product-id],[data-product],.product-card,.product-item,.product';
  const flight = '[data-flight-id],.flight-card,.flight-result';
  const price = '[itemprop="price"],[data-price],.price,.product-price,.fare';
  const title = 'h1,h2,h3,h4,[itemprop="name"],.product-title,.flight-number';
  const videoTitle = '.video-title,[data-video-id],a[href*="/watch"],a[href*="/video/"]';
  const rating = '[itemprop="ratingValue"],.rating,[data-rating]';
  const duration = '[itemprop="duration"],.duration,.video-duration';
  const all = document.querySelectorAll([product, flight, videoTitle, rating, duration,
    'a[href],button,input,textarea,select,form,video,nav,[role]'].join(','));
  const unique = {products:new Set(), flight_options:new Set(), video_titles:new Set()};
  const currencies = {products:new Map(), flight_options:new Map()};
  const text = el => (el?.innerText || '').trim().slice(0, 180).toLowerCase();
  const inside = (root, selector) => Array.from(root.querySelectorAll(selector)).find(visible);
  const addOffer = (el, group) => {
    const id = text(inside(el, title)) || el.getAttribute('data-product-id') ||
      el.getAttribute('data-flight-id') || el.getAttribute('aria-label');
    if (!id || unique[group].has(id)) return;
    unique[group].add(id);
    bump(group);
    const amount = text(inside(el, price));
    const money = amount.match(/(usd|pkr|eur|gbp|rs\.?|[$£€])\s*\d|\d\s*(usd|pkr|eur|gbp|rs\.?|[$£€])/i);
    if (!money) return;
    bump(group === 'products' ? 'priced_products' : 'priced_flights');
    const unit = money[1] || money[2];
    const map = currencies[group];
    map.set(unit, (map.get(unit) || 0) + 1);
  };
  let origin = false, destination = false;
  for (let i = 0; i < Math.min(all.length, 2000); i++) {
    const el = all[i];
    if (!visible(el)) continue;
    if (el.matches('a[href]') && (el.origin !== location.origin || el.hasAttribute('download'))) continue;
    if (el.matches(product)) addOffer(el, 'products');
    if (el.matches(flight)) addOffer(el, 'flight_options');
    if (el.matches(videoTitle) && text(el)) unique.video_titles.add(text(el));
    if (el.matches(rating) && /\d/.test(text(el))) bump('ratings');
    if (el.matches(duration) && /\d/.test(text(el))) bump('duration');
    if (el.matches('video') && (el.currentSrc || el.getAttribute('src') || el.querySelector('source[src]'))) bump('video');
    if (el.matches('nav,[role="navigation"]')) bump('navigation');
    if (el.matches('form')) bump('forms');
    if (el.matches('input[type=password]')) bump('login');
    if (!el.matches('input,select,button,a,[role=button],[role=link],[role=searchbox],[role=combobox]')) continue;
    const name = [el.getAttribute('aria-label'), el.getAttribute('placeholder'),
      el.labels && Array.from(el.labels, text).join(' '), text(el)].join(' ').toLowerCase();
    if (el.matches('input:not([readonly]),[role=searchbox],[role=combobox],select')) {
      if (el.matches('[type=search],[role=searchbox]') || /\bsearch\b/.test(name)) bump('search');
      if (el.matches('[type=date]') || /\b(departure date|return date|check.in date)\b/.test(name)) bump('date_input');
      if (/\b(origin|from|departure city)\b/.test(name)) origin = true;
      if (/\b(destination|to|arrival city)\b/.test(name)) destination = true;
    }
    if (/\b(sort|order by)\b/.test(name)) bump('sort');
    if (/\b(price range|filter by price|min price|max price|price filter)\b/.test(name)) bump('price_filter');
    if (el.matches('input,select,[role=searchbox],[role=combobox]')) continue;
    if (/\badd to (cart|bag|basket)\b/.test(name)) bump('add_to_cart');
    else if (/\b(cart|shopping bag|basket)\b/.test(name)) bump('cart');
    if (/\b(returns?|refunds?)\b/.test(name)) bump('returns_link');
    if (/\bcancell?ations?\b/.test(name)) bump('cancellation_link');
    if (/\b(details|view product)\b/.test(name) || el.matches('a[href*="/products/"]')) bump('details_link');
    if (/\bplay\b/.test(name)) bump('play_control');
  }
  counts.video_titles = unique.video_titles.size;
  if (origin && destination) bump('flight_search');
  for (const [group, map] of Object.entries(currencies)) {
    const maximum = Math.max(0, ...map.values());
    if (maximum >= 2) counts[group === 'products' ? 'same_currency_options' : 'same_currency_fares'] = maximum;
  }
  counts.truncated = all.length > 2000;
  return counts;
}
