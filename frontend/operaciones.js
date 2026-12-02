'use strict';

function roleSelect(selected) {
  const select = el('select', {}, Object.keys(ALLOW).map(role => opt(role, role)));
  select.value = selected;
  return select;
}

V.usuarios = async function () {
  const [users, audit, settings] = await Promise.all(['/users', '/audit', '/settings'].map(path => api(path)));
  const canEdit = ME.role === 'admin';
  const listing = el('div', {});
  const query = el('input', { type: 'search', placeholder: 'Buscar usuario o rol…' });

  function newUser() {
    const name = el('input', { required: true, minlength: 3, maxlength: 30, pattern: '[a-z0-9_]{3,30}', autocomplete: 'off' });
    const role = roleSelect('cajero');
    let account;
    editor('Nuevo usuario', el('div', { class: 'formGrid' }, field('Nombre de usuario', name), field('Rol', role)),
      async body => { account = await api('/users', { method: 'POST', body }); },
      () => ({ username: name.value, role: role.value }),
      async () => { await show('usuarios'); modal('Cuenta creada', panel(account.username, 'usuarios', el('p', {}, 'Contraseña temporal'), el('code', { class: 'codeBox' }, account.password_temporal))); });
  }

  function edit(u) {
    const role = roleSelect(u.role);
    const active = el('input', { type: 'checkbox', checked: u.active });
    editor('Editar usuario · ' + u.username,
      el('div', { class: 'formGrid' }, field('Rol', role), field('Cuenta activa', active)),
      body => api('/users/' + u.id, { method: 'PATCH', body }), () => ({ role: role.value, active: active.checked }), () => show('usuarios'));
  }

  function draw() {
    const rows = users.filter(u => (u.username + ' ' + u.role).toLowerCase().includes(query.value.trim().toLowerCase()));
    listing.replaceChildren(tableOr([
      ['Usuario', u => u.username], ['Rol', u => el('span', { class: 'pill' }, u.role)],
      ['Estado', u => u.active ? st('ACTIVO') : st('INACTIVO')],
      ['Acciones', u => canEdit && u.id !== users.find(user => user.username === ME.username)?.id ? el('div', { class: 'actions' }, tool('Editar', () => edit(u)), act('Cerrar sesiones', async () => {
        if (!confirm('¿Cerrar las sesiones de ' + u.username + '?')) return;
        const result = await api('/users/' + u.id + '/revoke-sessions', { method: 'POST' });
        toast('Sesiones cerradas: ' + result.revoked);
      })) : '—'],
    ], rows, 'Sin usuarios para esta búsqueda.'));
  }
  query.oninput = draw;
  draw();
  const roles = panel('Roles del sistema', 'lock', el('div', { class: 'miniList' }, Object.keys(ALLOW).map(role =>
    el('div', { class: 'miniRow' }, el('b', {}, role), users.filter(u => u.role === role).length + ' usuarios'))),
    tool('Ver permisos', () => show('seguridad')));
  return el('div', {}, adminTabs(),
    el('div', { class: 'dual' }, panel('Usuarios del sistema', 'usuarios', el('div', { class: 'tools' }, query, canEdit ? tool('+ Nuevo usuario', newUser) : ''), listing), roles),
    el('div', { class: 'dual adminBottom' }, panel('Configuración general', 'config', settingsEditor(settings)),
      panel('Registro de auditoría', 'list', tableOr(auditColumns, audit.slice(0, 8), 'Sin eventos registrados.'))));
};

V.caja = async function () {
  const s = await api('/cash/current');
  const input = el('input', { type: 'number', required: true, min: 0, step: '.01', value: s.open ? '' : '100.00', placeholder: '0.00' });
  const action = el('button', { type: 'submit' }, s.open ? 'Cerrar caja' : 'Abrir caja');
  const form = el('form', { class: 'stack' }, field(s.open ? 'Efectivo contado (S/)' : 'Fondo inicial (S/)', input), action);
  form.onsubmit = async e => {
    e.preventDefault();
    action.disabled = true;
    const cents = Math.round(Number(input.value) * 100);
    try {
      const result = await api(s.open ? '/cash/close' : '/cash/open', {
        method: 'POST', body: s.open ? { declared_cent: cents } : { opening_cent: cents },
      });
      await show('caja');
      toast(s.open ? 'Caja cerrada. Diferencia: ' + S(result.difference_cent) : 'Caja abierta.');
    } catch (err) { toast(err.message); } finally { action.disabled = false; }
  };
  return el('div', {},
    metrics(metric('Estado', s.open ? 'Abierta' : 'Cerrada', 'cash'), metric('Fondo inicial', S(s.opening_cent || 0), 'caja'),
      metric('Efectivo esperado', S(s.expected_cent || 0), 'pos'), metric('Responsable', ME.username, 'usuarios')),
    el('div', { class: 'dual' }, panel(s.open ? 'Cierre de caja' : 'Apertura de caja', 'cash', form),
      panel('Operaciones de venta', 'pos', el('div', { class: 'stack' },
        tool('Punto de venta →', () => show('pos')), tool('Ver pedidos →', () => show('pedidos')), tool('Comprobantes →', () => show('comprobantes'))))));
};

V.devoluciones = async function () {
  const [refunds, orders] = await Promise.all([api('/refunds'), api('/orders')]);
  const isManager = ['admin', 'gerente'].includes(ME.role);
  function request() {
    const eligible = orders.filter(o => o.paid_cent > 0);
    if (!eligible.length) return toast('Primero registra un pedido pagado.');
    const order = el('select', {}, eligible.map(o => opt(o.id, o.code + ' · ' + S(o.paid_cent))));
    const amount = el('input', { type: 'number', required: true, min: '.01', step: '.01' });
    const reason = el('input', { required: true, minlength: 3, maxlength: 200 });
    editor('Solicitar devolución', el('div', { class: 'formGrid' }, field('Pedido pagado', order), field('Importe (S/)', amount), field('Motivo', reason)),
      body => api('/refunds', { method: 'POST', body }),
      () => ({ order_id: +order.value, amount_cent: Math.round(+amount.value * 100), motivo: reason.value }), () => show('devoluciones'));
  }
  async function decide(f, approve) {
    const result = await api('/refunds/' + f.id + '/decide?approve=' + approve, { method: 'POST' });
    toast(approve ? 'Aprobada · ' + result.nota_credito.numero : 'Solicitud rechazada.');
    await show('devoluciones');
  }
  const approved = refunds.filter(f => f.status === 'APROBADA');
  return el('div', {},
    metrics(metric('Solicitudes', refunds.length, 'pedidos'), metric('Por aprobar', refunds.filter(f => f.status === 'SOLICITADA').length, 'list'),
      metric('Aprobadas', approved.length, 'cash'), metric('Importe devuelto', S(approved.reduce((n,f) => n + f.amount_cent, 0)), 'caja')),
    panel('Solicitudes y aprobaciones', 'cash', el('div', { class: 'tools' }, tool('Solicitar devolución', request)), tableOr([
      ['Solicitud', f => '#' + f.id], ['Pedido', f => orders.find(o => o.id === f.order_id)?.code || f.order_id],
      ['Importe', f => S(f.amount_cent)], ['Motivo', f => f.motivo], ['Estado', f => st(f.status)],
      ['Acciones', f => isManager && f.status === 'SOLICITADA' ? el('div', { class: 'actions' },
        act('Aprobar', () => decide(f, true)), act('Rechazar', () => decide(f, false))) : '—'],
    ], refunds, 'Sin solicitudes de devolución.')));
};

function ingredientThumb(name) {
  const known = { Mozzarella: 'queso', 'Salsa de tomate': 'tomate', Pepperoni: 'embutido', Masa: 'harina' };
  const art = known[name] || productArt(name);
  return art ? el('img', { class: 'thumb', src: '/art/' + art + '.webp', alt: '' }) : icon('inventario');
}

function newIngredient() {
  const name = el('input', { required: true, minlength: 2, maxlength: 100 });
  const unit = el('select', {}, ['g', 'ml', 'unidad'].map(u => opt(u, u)));
  const minimum = el('input', { required: true, type: 'number', min: 0, step: '.001', value: 0 });
  editor('Nuevo ítem de inventario', el('div', { class: 'formGrid' }, field('Nombre del insumo', name), field('Unidad de medida', unit), field('Stock mínimo', minimum)),
    body => api('/ingredients', { method: 'POST', body }), () => ({ name: name.value, unit: unit.value, stock_min: +minimum.value }), () => show('inventario'));
}

function orderDetails(order) {
  const timeline = el('div', { class: 'steps' }, st(order.status));
  const contact = el('div', { class: 'miniList' });
  const localTime = stamp => dayFormat(new Date(stamp), { timeZone: 'America/Lima', hour: '2-digit', minute: '2-digit' });
  api('/orders/' + order.id + '/tracking').then(data => {
    timeline.replaceChildren(...data.events.map(event => el('span', { class: 'done' },
      el('b', {}, event.status.replaceAll('_', ' ')), el('small', {}, localTime(event.time)))));
    contact.replaceChildren(...[['Cliente', data.customer || 'Sin cliente asociado'], ['Modalidad', data.channel], ['Mesa', data.table || '—']].map(([k, v]) => el('div', { class: 'miniRow' }, k, el('strong', {}, v))));
  }).catch(error => { contact.textContent = error.message; });
  return el('div', { class: 'stack' }, panel('Seguimiento del pedido', 'pedidos', el('h3', {}, order.code), timeline),
    panel('Datos del pedido', 'clientes', contact),
    panel('Detalle del pedido', 'pos', tbl(nameCols, order.lines), el('div', { class: 'cartTotal' }, 'Total', el('b', {}, S(order.total_cent)))),
    panel('Información de pago', 'cash', st(order.pay_status), el('p', {}, 'Cobrado: ' + S(order.paid_cent) + ' · Saldo: ' + S(order.due_cent))));
}

function saleReceipt(order, receipt, tender) {
  const info = el('div', { class: 'stack' },
    panel('Detalle de la venta', 'pos', el('div', { class: 'miniRow' }, 'N.º de operación', order.code),
      el('div', { class: 'miniRow' }, 'N.º de comprobante', receipt?.numero || 'Pendiente de emisión'),
      tbl(nameCols, order.lines), el('div', { class: 'cartTotal' }, 'Total pagado', el('b', {}, S(order.paid_cent)))),
    panel('Estado del cobro', 'cash', st(order.pay_status), ...(tender ? [
      el('div', { class: 'miniRow' }, 'Método de pago', tender.method),
      el('div', { class: 'miniRow' }, 'Monto recibido', S(tender.received)),
      el('div', { class: 'miniRow' }, 'Vuelto', S(tender.change)),
    ] : [])));
  const paper = receipt ? receiptPaper(receipt, order) : el('div', { class: 'paper' }, el('h3', {}, 'EL PALADAR DEL INKA'),
    el('p', {}, 'Detalle de cobro · ' + order.code), tbl(nameCols, order.lines), el('p', {}, 'Total ' + S(order.total_cent)));
  const dialog = modal('¡Venta completada con éxito!', el('div', { class: 'stack' },
    el('div', { class: 'saleSuccess' }, '✓  El cobro ha sido registrado en el sistema.'),
    el('div', { class: 'dual saleDetail' }, info, panel('Comprobante digital', 'pedidos', paper)),
    el('div', { class: 'actions' }, tool('Imprimir comprobante', () => window.print()), tool('Nueva venta', () => { dialog.close(); show('pos'); }))));
  dialog.classList.add('wideDialog', 'saleDialog');
}

async function customerDetail(customer) {
  const history = await api('/customers/' + customer.id + '/history');
  const profile = panel('Datos del cliente', 'clientes',
    el('div', { class: 'customerBadge' }, customer.name.trim().split(/\s+/).slice(0,2).map(w => w[0]).join('').toUpperCase()),
    el('h2', {}, customer.name), el('p', {}, customer.contact || 'Sin contacto registrado'),
    el('p', {}, customer.consent ? 'Acepta comunicaciones de marketing' : 'Sin consentimiento de marketing'));
  const points = panel('Programa de fidelización', 'clientes', el('div', { class: 'loyaltyBalance' }, customer.points, el('small', {}, ' puntos acumulados')),
    tableOr([['Movimiento', m => m.tipo], ['Puntos', m => m.points], ['Pedido', m => m.order]], history.points, 'Sin movimientos de puntos.'));
  const purchases = panel('Historial de compras', 'pedidos', tableOr(orderCols, history.orders, 'Sin compras vinculadas.'));
  const d = modal('Resumen y fidelización', el('div', { class: 'customerLayout' }, profile, el('div', { class: 'stack' }, points, purchases)));
  d.classList.add('wideDialog');
}


async function developmentWorkspace() {
  const info = await api('/development/workspace');
  const code = el('pre', { class: 'codeBox sourcePreview' });
  const filename = el('h3', {}, 'frontend/index.html');
  let selected = '';
  async function preview(name) {
    selected = name;
    const response = await fetch('/' + name);
    if (!response.ok) throw Error('No se pudo leer el archivo.');
    const source = await response.text();
    if (selected !== name) return;
    filename.textContent = 'frontend/' + name;
    code.textContent = source.split('\n').slice(0, 80).map((line, i) => String(i + 1).padStart(2) + '   ' + line).join('\n');
  }
  const sections = Object.entries(info.sections).map(([directory, files]) =>
    el('details', { class: 'endpoint', open: directory === 'frontend' }, el('summary', {}, directory),
      el('div', { class: 'fileList' }, files.map(name => directory === 'frontend'
        ? act(name, () => preview(name)) : el('code', {}, name)))));
  await preview('index.html');
  const project = panel(info.project, 'config', ...sections);
  const runtime = panel('Entorno de ejecución', 'ia', ...Object.entries(info.runtime).map(([name, value]) =>
    el('div', { class: 'miniRow' }, name, el('code', {}, value))), act('Documentación API', apiConsole));
  const source = el('section', { class: 'panel' }, filename, code);
  const frame = el('iframe', { title: 'Vista previa de la aplicación', src: '/', tabindex: '-1', loading: 'lazy', inert: true });
  const app = panel('Paladar Inka AI', 'dashboard', el('div', { class: 'appPreview' }, frame),
    el('a', { class: 'docLink', href: '/', target: '_blank', rel: 'noopener' }, 'Abrir aplicación ↗'));
  const dialog = modal('Entorno de desarrollo', el('div', { class: 'devLayout' }, project, runtime, source, app));
  dialog.classList.add('wideDialog', 'devDialog');
}


function changeMyPassword() {
  const current = el('input', {type:'password', autocomplete:'current-password', required:true});
  const next = el('input', {type:'password', autocomplete:'new-password', minlength:14, required:true});
  const verify = el('input', {type:'password', autocomplete:'new-password', minlength:14, required:true});
  editor('Cambiar mi contraseña', el('div', {class:'stack'},
    field('Contraseña actual', current), field('Nueva contraseña (mínimo 14 caracteres)', next), field('Repetir nueva contraseña', verify)),
    body => api('/auth/password', {method:'POST',body}), () => {
      if (next.value !== verify.value) throw Error('Las contraseñas nuevas deben coincidir.');
      return {current:current.value,new:next.value};
    }, () => { ME=null;cart=[];pending=null;loginView();toast('Contraseña actualizada. Inicia sesión nuevamente.'); });
}
