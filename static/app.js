const $ = (selector) => document.querySelector(selector);
const rub = (value) => new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', maximumFractionDigits: value % 100 ? 2 : 0 }).format(value / 100);
const pct = (value) => value === null ? '—' : `${new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 1 }).format(value)}%`;
const day = (value) => new Date(`${value}T00:00:00`).toLocaleDateString('ru-RU');
const esc = (value) => String(value).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tone = (value) => value < 0 ? 'negative' : 'positive';
let data, view = 'overview', requestId = 0;
const views = {
  overview: ['Обзор бизнеса', 'Вся картина бизнеса — от продажи до прибыли.'],
  receipts: ['Поступления', 'Закупочные партии — основа точной себестоимости.'],
  sales: ['Продажи', 'Выручка, расходы и результат каждой продажи.'],
  inventory: ['Товарные остатки', 'Товар и вложенные в него деньги на конец периода.'],
};

async function api(url, options) {
  const response = await fetch(url, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Не удалось выполнить запрос. Попробуйте ещё раз.');
  return body;
}
function notice(message = '', error = false) {
  $('#notice').textContent = message;
  $('#notice').hidden = !message;
  $('#notice').className = error ? 'error' : '';
}
async function load(message = '') {
  const id = ++requestId;
  const button = $('#period-form button');
  button.disabled = true;
  button.textContent = 'Загрузка…';
  $('#report').setAttribute('aria-busy', 'true');
  notice();
  try {
    const result = await api(`/api/report?${new URLSearchParams(new FormData($('#period-form')))}`);
    if (id !== requestId) return;
    data = result;
    $('#operation-form [name=product_id]').innerHTML = data.catalog.map((p) => `<option value="${p.id}">${esc(p.name)}</option>`).join('');
    render();
    notice(message);
  } catch (error) {
    if (id !== requestId) return;
    // Hide the previous report so it cannot be mistaken for the requested period.
    data = null;
    $('#report').innerHTML = '<div class="panel empty">Отчёт не загружен. Проверьте период и нажмите «Применить» ещё раз.</div>';
    notice(error.message || 'Нет связи с сервером. Проверьте, запущено ли приложение.', true);
  } finally {
    if (id === requestId) {
      button.disabled = false;
      button.textContent = 'Применить';
      $('#report').setAttribute('aria-busy', 'false');
    }
  }
}
function panel(title, subtitle, content, tag = '') {
  return `<section class="panel"><div class="panel-header"><div><h2>${title}</h2><p>${subtitle}</p></div>${tag ? `<span class="small-tag">${tag}</span>` : ''}</div>${content}</section>`;
}
function table(headers, rows, empty = 'За выбранный период операций нет.') {
  if (!rows.length) return `<div class="empty">${empty}</div>`;
  return `<div class="table-wrap"><table><thead><tr>${headers.map((h) => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map((row) => `<tr>${row.map((cell) => `<td>${cell}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
function metric(label, value, note, featured = false) {
  return `<article class="metric ${featured ? 'featured' : ''}"><div class="metric-label">${label}<span aria-hidden="true">↗</span></div><div class="metric-value">${value}</div><div class="metric-note">${note}</div></article>`;
}
function overview() {
  const t = data.totals;
  const bars = [['Выручка',t.revenue,''], ['Себестоимость',t.cogs,'cost'], ['Расходы',t.expenses,'expense'], ['Прибыль',t.profit,'profit']];
  const max = Math.max(...bars.map((b) => Math.abs(b[1])), 1);
  const structure = `<div class="waterfall">${bars.map(([label, amount, css]) => `<div class="bar-row"><span>${label}</span><div class="bar-track"><div class="bar-fill ${css}" style="width:${Math.abs(amount) / max * 100}%"></div></div><strong class="${amount < 0 ? 'negative' : ''}">${rub(amount)}</strong></div>`).join('')}</div>`;
  const markets = `<div class="market-list">${data.marketplaces.map((m) => `<div class="market-row"><span class="market-logo ${m.name === 'Wildberries' ? 'wb' : ''}">${m.name === 'Ozon' ? 'O' : 'WB'}</span><div class="market-name">${esc(m.name)}<small>Выручка ${rub(m.revenue)} · расходы ${rub(m.expenses)}</small></div><div class="market-value ${tone(m.profit)}">${rub(m.profit)}<small>Прибыль · ${pct(m.margin)}</small></div></div>`).join('') || '<p class="empty">Продаж за период нет.</p>'}</div>`;
  const products = table(['Товар','Продано, шт.','Выручка','Себестоимость','Расходы','Прибыль','Маржа'], data.products.map((p) => [esc(p.name),p.quantity,rub(p.revenue),rub(p.cogs),rub(p.expenses),`<strong class="${tone(p.profit)}">${rub(p.profit)}</strong>`,pct(p.margin)]));
  return `<div class="metrics">${metric('Выручка',rub(t.revenue),`Продано ${t.quantity} шт. за период`)}${metric('Прибыль',rub(t.profit),'После себестоимости и расходов',true)}${metric('Маржинальность',pct(t.margin),'Прибыль / выручка × 100%')}${metric('Деньги в остатках',rub(t.stock_value),`По закупочной стоимости · ${day(data.period.end)}`)}</div><div class="overview-grid">${panel('Из чего складывается прибыль','Выручка − себестоимость − расходы',structure,'FIFO')}${panel('Результат по площадкам','Сравнение прибыли и расходов',markets,`${data.marketplaces.length} из 2 площадок`)}</div>${panel('Эффективность товаров','Какие товары зарабатывают для бизнеса',products)}${salesTable()}<div class="table-foot">Расходы: комиссия ${rub(t.commission)} · логистика ${rub(t.logistics)} · реклама ${rub(t.advertising)}. Налоги и общехозяйственные расходы не учитываются.</div>`;
}
function salesTable() {
  return panel('Продажи и детализация','Нажмите «Расчёт», чтобы проверить себестоимость и прибыль',table(['Товар / дата','Площадка','Кол-во','Выручка','Себестоимость','Расходы','Прибыль',''],data.sales.map((s) => [`${esc(s.product)}<span class="subline">${day(s.date)} · №${s.id}</span>`,esc(s.marketplace),`${s.quantity} шт.`,rub(s.revenue),rub(s.cogs),rub(s.expenses),`<strong class="${tone(s.profit)}">${rub(s.profit)}</strong>`,`<button class="table-link" data-sale="${s.id}" aria-label="Расчёт продажи №${s.id}">Расчёт ↗</button>`])));
}
function render() {
  const [title, subtitle] = views[view];
  $('#page-title').textContent = title;
  $('#page-subtitle').textContent = subtitle;
  document.querySelectorAll('.nav').forEach((b) => {
    b.classList.toggle('active', b.dataset.view === view);
    if (b.dataset.view === view) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
  });
  if (!data) return;
  const content = {
    overview,
    sales: salesTable,
    receipts: () => panel('Закупочные партии','Одна строка — одна партия с собственной закупочной ценой',table(['Товар / партия','Дата','Количество','Цена за единицу','Стоимость'],data.receipts.map((r) => [`${esc(r.product)}<span class="subline">Партия №${r.id}</span>`,day(r.date),`${r.quantity} шт.`,rub(r.unit_cost),rub(r.value)]))),
    inventory: () => panel('Остатки по партиям',`Состояние на ${day(data.period.end)}. Начало периода не ограничивает остатки.`,table(['Товар / партия','Дата поступления','Осталось','Цена закупки','Стоимость остатка'],data.inventory.map((r) => [`${esc(r.product)}<span class="subline">Партия №${r.id}</span>`,day(r.date),`${r.quantity} шт.`,rub(r.unit_cost),rub(r.value)]),'На конец периода товарных остатков нет.') + `<div class="table-foot">Всего в остатках: <strong>${rub(data.totals.stock_value)}</strong></div>`),
  };
  $('#report').innerHTML = content[view]();
}
function showSale(id) {
  const sale = data.sales.find((s) => s.id === id);
  if (!sale) return;
  const rows = [['Выручка',sale.revenue],['Себестоимость FIFO',sale.cogs],['Комиссия',sale.commission],['Логистика',sale.logistics],['Реклама',sale.advertising]];
  $('#sale-detail').innerHTML = `<div class="detail-summary"><strong>${esc(sale.product)} · ${esc(sale.marketplace)}</strong><br>${day(sale.date)} · Продажа №${sale.id} · ${sale.quantity} шт. × ${rub(sale.unit_price)}</div><h3>Списание партий FIFO</h3>${sale.batches.map((b) => `<div class="detail-batch">Партия №${b.id} от ${day(b.date)}<br>${b.quantity} шт. × ${rub(b.unit_cost)} = <strong>${rub(b.cost)}</strong></div>`).join('')}<h3>Финансовый результат</h3>${rows.map(([label,value]) => `<div class="detail-row"><span>${label}</span><strong>${rub(value)}</strong></div>`).join('')}<div class="detail-row total"><span>Прибыль</span><span class="${tone(sale.profit)}">${rub(sale.profit)}</span></div><p class="form-hint">Прибыль = выручка − себестоимость − комиссия − логистика − реклама.<br>Маржинальность: ${pct(sale.revenue ? sale.profit / sale.revenue * 100 : null)}.</p>`;
  $('#detail-dialog').showModal();
}
$('#period-form').addEventListener('submit', (event) => { event.preventDefault(); load(); });
document.querySelectorAll('.nav').forEach((button) => button.addEventListener('click', () => { view = button.dataset.view; render(); }));
$('#report').addEventListener('click', (event) => { const button = event.target.closest('[data-sale]'); if (button) showSale(Number(button.dataset.sale)); });
document.querySelectorAll('[data-close]').forEach((button) => button.addEventListener('click', () => button.closest('dialog').close()));
const operationForm = $('#operation-form');
function updateKind() {
  const isSale = operationForm.elements.kind.value === 'sales';
  $('#sale-fields').hidden = !isSale;
  $('#price-label').textContent = isSale ? 'Цена продажи за единицу, ₽' : 'Цена закупки за единицу, ₽';
}
operationForm.elements.kind.addEventListener('change', updateKind);
$('#add-operation').addEventListener('click', () => {
  if (!data) return notice('Сначала загрузите отчёт.', true);
  operationForm.reset();
  operationForm.elements.kind.value = view === 'sales' ? 'sales' : 'receipts';
  $('#form-error').hidden = true;
  updateKind();
  $('#operation-dialog').showModal();
});
operationForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(operationForm));
  const kind = payload.kind;
  payload.product_id = Number(payload.product_id);
  payload.quantity = Number(payload.quantity);
  const save = $('#save-button');
  save.disabled = true;
  save.textContent = 'Сохраняем…';
  $('#form-error').hidden = true;
  try {
    await api(`/api/${kind}`, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    $('#operation-dialog').close();
    const {start,end} = Object.fromEntries(new FormData($('#period-form')));
    await load(payload.date < start || payload.date > end ? 'Операция сохранена. Её дата вне выбранного периода — измените фильтр, чтобы увидеть её в таблице.' : 'Операция сохранена. Показатели пересчитаны.');
  } catch (error) {
    $('#form-error').textContent = error.message || 'Нет связи с сервером. Введённые данные сохранены в форме.';
    $('#form-error').hidden = false;
  } finally {
    save.disabled = false;
    save.textContent = 'Сохранить операцию';
  }
});
load();
