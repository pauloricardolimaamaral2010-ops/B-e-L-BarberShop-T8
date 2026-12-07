
// Fallback de imagem sem atributo inline (evita problemas de aspas em strings JS)
document.addEventListener('error', function (e) {
  var t = e.target;
  if (t && t.tagName === 'IMG' && t.getAttribute('data-fallback') !== '1') {
    t.setAttribute('data-fallback', '1');
    t.src = '/static/img/placeholder.png';
  }
}, true);
/* B&L Barbershop — admin panel JS */

(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };

  function esc(s) {
    return String(s === null || s === undefined ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function money(v) {
    return 'R$ ' + (Number(v || 0)).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  async function fetchJson(url, opts) {
    opts = opts || {};
    if (opts.body !== undefined && typeof opts.body === 'string' && !(opts.headers && opts.headers['Content-Type'])) {
      opts.headers = Object.assign({ 'Content-Type': 'application/json' }, opts.headers || {});
    }
    var res = await fetch(url, opts);
    var json = await res.json().catch(function () { return {}; });
    return { status: res.status, json: json };
  }

  function toast(msg, isErr) {
    var t = $('painelToast');
    if (!t) return;
    t.textContent = msg;
    t.style.borderColor = isErr ? '#f97316' : 'rgba(255,255,255,0.14)';
    t.hidden = false;
    clearTimeout(t._timer);
    t._timer = setTimeout(function () { t.hidden = true; }, 3200);
  }

  function abrirModal(titulo, html) {
    $('painelModalTitle').textContent = titulo || '';
    $('painelModalBody').innerHTML = html;
    $('painelModal').hidden = false;
  }
  function fecharModal() { $('painelModal').hidden = true; $('painelModalBody').innerHTML = ''; }

  // ---------------- Notifications ----------------

  function renderListaNotifs(d) {
    var body = $('notificacoesBody');
    if (!body) return;
    var itens = (d && d.itens) || [];
    if (!itens.length) { body.innerHTML = '<tr class="loading"><td colspan="4">Nenhuma notificação.</td></tr>'; return; }
    body.innerHTML = itens.map(function (n) {
      return '<tr class="' + (n.lida ? '' : 'notif-unread') + '">' +
        '<td>' + esc((n.criada_em || '').replace('T', ' ')) + '</td>' +
        '<td>' + esc(n.tipo) + '</td>' +
        '<td>' + esc(n.mensagem) + '</td>' +
        '<td>' + (n.lida ? '<span class="badge">Lida</span>' : '<button class="btn btn-small" data-notif-ler="' + n.id + '">Marcar como lida</button>') + '</td></tr>';
    }).join('');
    body.querySelectorAll('[data-notif-ler]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        await fetchJson('/api/admin/notificacoes/' + btn.getAttribute('data-notif-ler') + '/ler', { method: 'POST' });
        refreshNotificacoes();
      });
    });
  }

  async function refreshNotificacoes() {
    try {
      var r = await fetchJson('/api/admin/notificacoes');
      var d = r.json;
      window.__notifs = d;
      var badge = $('notifBadge');
      if (badge) {
        badge.textContent = d.nao_lidas > 0 ? String(d.nao_lidas) : '0';
        badge.hidden = !(d.nao_lidas > 0);
      }
      renderListaNotifs(d);
    } catch (e) { /* silent */ }
  }

  // ---------------- Agendamentos ----------------

  async function getServicos() {
    var r = await fetchJson('/api/admin/servicos'); return r.json.itens || [];
  }
  async function getBarbeiros() {
    var r = await fetchJson('/api/admin/barbeiros'); return r.json.itens || [];
  }

  function statusPill(s) { return '<span class="status-pill status-' + esc(s) + '">' + esc(s) + '</span>'; }

  async function initAgendamentos() {
    var barbeiros = await getBarbeiros();
    var sel = $('filtroBarber');
    sel.innerHTML = '<option value="">Todos os barbeiros</option>' +
      barbeiros.map(function (b) { return '<option value="' + b.id + '">' + esc(b.nome) + '</option>'; }).join('');
    var params = new URLSearchParams(window.location.search);
    if (params.get('barbeiro')) sel.value = params.get('barbeiro');

    $('filtrosForm').addEventListener('submit', function (e) { e.preventDefault(); carregarAgendamentos(); });
    $('limparFiltros').addEventListener('click', function () {
      $('filtrosForm').reset();
      carregarAgendamentos();
    });
    $('novoAgendamentoBtn').addEventListener('click', novoAgendamentoModal);
    await carregarAgendamentos();
  }

  async function carregarAgendamentos() {
    var params = new URLSearchParams();
    $('filtrosForm').querySelectorAll('[name]').forEach(function (i) { if (i.value) params.set(i.name, i.value); });
    var r = await fetchJson('/api/admin/agendamentos?' + params.toString());
    var itens = r.json.itens || [];
    var body = $('agendamentosBody');
    if (!itens.length) { body.innerHTML = '<tr class="loading"><td colspan="9">Nenhum agendamento encontrado.</td></tr>'; return; }
    body.innerHTML = itens.map(function (a) {
      return '<tr>' +
        '<td>' + a.id + '</td>' +
        '<td>' + esc(a.nome) + '</td>' +
        '<td>' + esc(a.telefone) + '</td>' +
        '<td>' + esc(a.servico) + '</td>' +
        '<td>' + esc(a.barbeiro) + '</td>' +
        '<td>' + esc(a.data) + '</td>' +
        '<td>' + esc(a.hora) + '</td>' +
        '<td>' + statusPill(a.status) + '</td>' +
        '<td class="actions">' +
          '<button class="btn btn-small" data-detalhe="' + a.id + '">Detalhes</button>' +
          (a.status === 'pendente' ?
            '<button class="btn btn-small btn-primary" data-acao="confirmar" data-id="' + a.id + '">Confirmar</button>' +
            '<button class="btn btn-small" data-acao="recusar" data-id="' + a.id + '">Recusar</button>' : '') +
          ((a.status === 'confirmado' || a.status === 'pendente') ?
            '<button class="btn btn-small btn-primary" data-acao="concluir" data-id="' + a.id + '">Concluir</button>' : '') +
          ((a.status !== 'cancelado' && a.status !== 'concluido' && a.status !== 'recusado') ?
            '<button class="btn btn-small btn-danger" data-acao="cancelar" data-id="' + a.id + '">Cancelar</button>' : '') +
          '<button class="btn btn-small btn-danger" data-excluir="' + a.id + '">Excluir</button>' +
        '</td></tr>';
    }).join('');

    body.querySelectorAll('[data-acao]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        var id = btn.getAttribute('data-id');
        var acao = btn.getAttribute('data-acao');
        if (acao === 'cancelar' && !confirm('Cancelar este agendamento?')) return;
        var r = await fetchJson('/api/admin/agendamentos/' + id + '/status', { method: 'POST', body: JSON.stringify({ status: acao }) });
        toast(r.json.mensagem || (r.json.ok ? 'OK' : 'Falha.'), !r.json.ok);
        if (r.json.ok) carregarAgendamentos();
      });
    });
    body.querySelectorAll('[data-excluir]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        if (!confirm('Excluir este agendamento?')) return;
        await fetchJson('/api/admin/agendamentos/' + btn.getAttribute('data-excluir'), { method: 'DELETE' });
        toast('Agendamento excluído.');
        carregarAgendamentos();
      });
    });
    body.querySelectorAll('[data-detalhe]').forEach(function (btn) {
      btn.addEventListener('click', async function () { mostrarDetalheAgendamento(btn.getAttribute('data-detalhe')); });
    });
  }

  async function mostrarDetalheAgendamento(id) {
    var r = await fetchJson('/api/admin/agendamentos/' + id);
    var a = r.json.agendamento;
    if (!a) { toast('Agendamento não encontrado.', true); return; }
    var rows = [
      ['ID', a.id], ['Cliente', a.nome], ['Telefone', a.telefone], ['WhatsApp', a.whatsapp],
      ['E-mail', a.email || '—'], ['Serviço', a.servico + ' (' + money(a.preco) + ')'],
      ['Barbeiro', a.barbeiro], ['Data', a.data], ['Horário', a.hora],
      ['Status', statusPill(a.status)], ['Observação', a.observacao || '—'], ['Criado em', a.criado_em],
    ];
    var html = '<table class="table" style="min-width:0;"><tbody>' +
      rows.map(function (row) { return '<tr><td class="muted" style="width:38%;">' + esc(row[0]) + '</td><td>' + (typeof row[1] === 'string' ? esc(row[1]) : row[1]) + '</td></tr>'; }).join('') +
      '</tbody></table>' +
      '<div class="actions" style="margin-top:1.2rem;">' +
        (a.status === 'pendente' ? '<button class="btn btn-small btn-primary" data-modal-acao="confirmar">Confirmar</button><button class="btn btn-small" data-modal-acao="recusar">Recusar</button>' : '') +
        ((a.status === 'confirmado' || a.status === 'pendente') ? '<button class="btn btn-small btn-primary" data-modal-acao="concluir">Marcar como concluído</button>' : '') +
        ((a.status !== 'cancelado' && a.status !== 'concluido' && a.status !== 'recusado') ? '<button class="btn btn-small btn-danger" data-modal-acao="cancelar">Cancelar</button>' : '') +
      '</div>';
    abrirModal('Agendamento #' + a.id, html);
    document.querySelectorAll('[data-modal-acao]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        var r2 = await fetchJson('/api/admin/agendamentos/' + id + '/status', { method: 'POST', body: JSON.stringify({ status: btn.getAttribute('data-modal-acao') }) });
        toast(r2.json.mensagem || 'OK', !r2.json.ok);
        if (r2.json.ok) { fecharModal(); carregarAgendamentos(); }
      });
    });
  }

  async function novoAgendamentoModal() {
    var servicos = await getServicos();
    var barbeiros = await getBarbeiros();
    var hoje = new Date().toISOString().slice(0, 10);
    var html =
      '<form id="novoAgForm" class="form-card" style="max-width:100%;">' +
        '<div class="form-row-2">' +
          '<div class="form-group"><label>Nome *</label><input name="nome" required></div>' +
          '<div class="form-group"><label>Telefone *</label><input name="telefone" required placeholder="(63) 99999-9999"></div>' +
        '</div>' +
        '<div class="form-row-2">' +
          '<div class="form-group"><label>WhatsApp</label><input name="whatsapp"></div>' +
          '<div class="form-group"><label>E-mail</label><input name="email" type="email"></div>' +
        '</div>' +
        '<div class="form-row-2">' +
          '<div class="form-group"><label>Serviço *</label><select name="servico_id" required>' +
            servicos.map(function (s) { return '<option value="' + s.id + '">' + esc(s.nome) + ' — ' + money(s.preco) + '</option>'; }).join('') + '</select></div>' +
          '<div class="form-group"><label>Barbeiro *</label><select name="barbeiro_id" required>' +
            barbeiros.filter(function (b) { return b.ativo; }).map(function (b) { return '<option value="' + b.id + '">' + esc(b.nome) + '</option>'; }).join('') + '</select></div>' +
        '</div>' +
        '<div class="form-row-2">' +
          '<div class="form-group"><label>Data *</label><input name="data" type="date" required value="' + hoje + '"></div>' +
          '<div class="form-group"><label>Horário *</label><input name="hora" type="time" required></div>' +
        '</div>' +
        '<div class="form-row-2">' +
          '<div class="form-group"><label>Status</label><select name="status"><option value="confirmado">confirmado</option><option value="pendente">pendente</option></select></div>' +
          '<div class="form-group"><label>Observação</label><input name="observacao" maxlength="280"></div>' +
        '</div>' +
        '<p class="toast-inline" id="novoAgErro" style="color:#f97316;"></p>' +
        '<div class="form-actions"><button class="btn btn-primary" type="submit">Criar agendamento</button></div>' +
      '</form>';
    abrirModal('Novo agendamento', html);
    $('novoAgForm').addEventListener('submit', async function (e) {
      e.preventDefault();
      var fd = new FormData(e.target);
      var body = Object.fromEntries(fd.entries());
      body.telefone = String(body.telefone || '').replace(/\D/g, '');
      var r = await fetchJson('/api/admin/agendamentos', { method: 'POST', body: JSON.stringify(body) });
      if (!r.json.ok) { $('novoAgErro').textContent = r.json.erro || 'Falha ao criar.'; return; }
      fecharModal(); toast('Agendamento criado!'); carregarAgendamentos();
    });
  }

  // ---------------- Serviços ----------------

  async function initServicos() {
    $('novoServicoBtn').addEventListener('click', novoServicoModal);
    await carregarServicos();
  }

  async function carregarServicos() {
    var r = await fetchJson('/api/admin/servicos');
    var itens = r.json.itens || [];
    var body = $('servicosBody');
    if (!itens.length) { body.innerHTML = '<tr class="loading"><td colspan="8">Nenhum serviço cadastrado.</td></tr>'; return; }
    body.innerHTML = itens.map(function (s) {
      var fotos = [];
      try { fotos = JSON.parse(s.fotos || '[]'); } catch (e) { fotos = []; }
      return '<tr>' +
        '<td>' + s.id + '</td>' +
        '<td>' + esc(s.nome) + '</td>' +
        '<td>' + esc(s.descricao || '') + '</td>' +
        '<td>' + money(s.preco) + '</td>' +
        '<td>' + s.duracao_min + ' min</td>' +
        '<td>' + (s.ativo ? '<span class="badge">Ativo</span>' : '<span class="badge">Inativo</span>') + '</td>' +
        '<td>' + (fotos.length ? '<img src="/static/' + esc(fotos[0]) + '" alt="">' : '—') + '</td>' +
        '<td class="actions">' +
          '<button class="btn btn-small" data-editar-servico="' + s.id + '">Editar</button>' +
          '<button class="btn btn-small" data-fotos-servico="' + s.id + '">Fotos</button>' +
          '<button class="btn btn-small" data-toggle-servico="' + s.id + '" data-ativo="' + s.ativo + '">' + (s.ativo ? 'Desativar' : 'Ativar') + '</button>' +
          '<button class="btn btn-small btn-danger" data-excluir-servico="' + s.id + '">Excluir</button>' +
        '</td></tr>';
    }).join('');

    body.querySelectorAll('[data-editar-servico]').forEach(function (btn) {
      btn.addEventListener('click', async function () { editarServicoModal(parseInt(btn.getAttribute('data-editar-servico'), 10)); });
    });
    body.querySelectorAll('[data-fotos-servico]').forEach(function (btn) {
      btn.addEventListener('click', async function () { fotosServicoModal(parseInt(btn.getAttribute('data-fotos-servico'), 10)); });
    });
    body.querySelectorAll('[data-toggle-servico]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        var id = btn.getAttribute('data-toggle-servico');
        var ativo = btn.getAttribute('data-ativo') === '1';
        // busca servico atual
        var r = await fetchJson('/api/admin/servicos');
        var s = (r.json.itens || []).filter(function (x) { return x.id == id; })[0];
        await fetchJson('/api/admin/servicos/' + id, { method: 'PUT', body: JSON.stringify({ nome: s.nome, descricao: s.descricao, preco: s.preco, duracao_min: s.duracao_min, ativo: !ativo }) });
        carregarServicos();
      });
    });
    body.querySelectorAll('[data-excluir-servico]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        if (!confirm('Excluir este serviço?')) return;
        var r = await fetchJson('/api/admin/servicos/' + btn.getAttribute('data-excluir-servico'), { method: 'DELETE' });
        if (r.json.ok) { toast('Serviço excluído.'); carregarServicos(); }
        else { toast(r.json.erro || 'Falha ao excluir.', true); }
      });
    });
  }

  function novoServicoModal() {
    var html =
      '<form id="novoServicoForm" class="form-card" style="max-width:100%;">' +
        '<div class="form-group"><label>Nome *</label><input name="nome" required></div>' +
        '<div class="form-group"><label>Descrição</label><textarea name="descricao" rows="2"></textarea></div>' +
        '<div class="form-row-2">' +
          '<div class="form-group"><label>Preço (R$)</label><input name="preco" type="number" min="0" step="0.01" value="0"></div>' +
          '<div class="form-group"><label>Duração (min)</label><input name="duracao_min" type="number" min="5" value="30"></div>' +
        '</div>' +
        '<div class="form-group"><label><input type="checkbox" name="ativo" checked> Ativo</label></div>' +
        '<div class="form-actions"><button class="btn btn-primary" type="submit">Adicionar serviço</button></div>' +
      '</form>';
    abrirModal('Adicionar serviço', html);
    $('novoServicoForm').addEventListener('submit', async function (e) {
      e.preventDefault();
      var fd = new FormData(e.target);
      var body = { nome: fd.get('nome'), descricao: fd.get('descricao'), preco: parseFloat(fd.get('preco')) || 0, duracao_min: parseInt(fd.get('duracao_min'), 10) || 30, ativo: fd.get('ativo') !== null };
      var r = await fetchJson('/api/admin/servicos', { method: 'POST', body: JSON.stringify(body) });
      if (!r.json.ok) { toast(r.json.erro || 'Falha.', true); return; }
      fecharModal(); toast('Serviço adicionado!'); carregarServicos();
    });
  }

  async function editarServicoModal(id) {
    var r = await fetchJson('/api/admin/servicos');
    var s = (r.json.itens || []).filter(function (x) { return x.id === id; })[0];
    if (!s) return;
    var html =
      '<form id="editarServicoForm" class="form-card" style="max-width:100%;">' +
        '<div class="form-group"><label>Nome *</label><input name="nome" required value="' + esc(s.nome) + '"></div>' +
        '<div class="form-group"><label>Descrição</label><textarea name="descricao" rows="2">' + esc(s.descricao || '') + '</textarea></div>' +
        '<div class="form-row-2">' +
          '<div class="form-group"><label>Preço (R$)</label><input name="preco" type="number" min="0" step="0.01" value="' + s.preco + '"></div>' +
          '<div class="form-group"><label>Duração (min)</label><input name="duracao_min" type="number" min="5" value="' + s.duracao_min + '"></div>' +
        '</div>' +
        '<div class="form-group"><label><input type="checkbox" name="ativo" ' + (s.ativo ? 'checked' : '') + '> Ativo</label></div>' +
        '<div class="form-actions"><button class="btn btn-primary" type="submit">Salvar</button></div>' +
      '</form>';
    abrirModal('Editar serviço', html);
    $('editarServicoForm').addEventListener('submit', async function (e) {
      e.preventDefault();
      var fd = new FormData(e.target);
      var body = { nome: fd.get('nome'), descricao: fd.get('descricao'), preco: parseFloat(fd.get('preco')) || 0, duracao_min: parseInt(fd.get('duracao_min'), 10) || 30, ativo: fd.get('ativo') !== null };
      var r = await fetchJson('/api/admin/servicos/' + id, { method: 'PUT', body: JSON.stringify(body) });
      if (!r.json.ok) { toast(r.json.erro || 'Falha.', true); return; }
      fecharModal(); toast('Serviço atualizado!'); carregarServicos();
    });
  }

  async function fotosServicoModal(id) {
    var r = await fetchJson('/api/admin/servicos');
    var s = (r.json.itens || []).filter(function (x) { return x.id === id; })[0];
    if (!s) return;
    var fotos = [];
    try { fotos = JSON.parse(s.fotos || '[]'); } catch (e) { fotos = []; }
    var html =
      '<p class="muted">Adicionar fotografias do serviço. Se adicionar novas, a lista é substituída.</p>' +
      '<div class="fotos-atuais" style="display:flex;gap:.5rem;flex-wrap:wrap;margin:.8rem 0;">' +
        (fotos.length ? fotos.map(function (f) { return '<img src="/static/' + esc(f) + '" alt="" style="width:70px;height:70px;object-fit:cover;border-radius:8px;">'; }).join('') : '<span class="muted">Sem fotos.</span>') +
      '</div>' +
      '<form id="fotosServicoForm">' +
        '<input type="file" name="arquivos" multiple accept="image/*">' +
        '<div class="form-actions"><button class="btn btn-primary" type="submit">Enviar fotos</button></div>' +
      '</form>';
    abrirModal('Fotos do serviço', html);
    $('fotosServicoForm').addEventListener('submit', async function (e) {
      e.preventDefault();
      var fd = new FormData();
      var files = e.target.querySelector('input[type="file"]').files;
      for (var i = 0; i < files.length; i++) fd.append('arquivos', files[i]);
      var r = await fetchJson('/api/admin/servicos/' + id + '/fotos', { method: 'POST', body: fd });
      if (r.json.ok) { toast('Fotos enviadas!'); fecharModal(); carregarServicos(); }
      else { toast('Falha no upload.', true); }
    });
  }

  // ---------------- Barbeiros ----------------

  async function initBarbeiros() {
    $('novoBarberBtn').addEventListener('click', novoBarberModal);
    await carregarBarbeiros();
  }

  async function carregarBarbeiros() {
    var r = await fetchJson('/api/admin/barbeiros');
    var itens = r.json.itens || [];
    var body = $('barbeirosBody');
    if (!itens.length) { body.innerHTML = '<tr class="loading"><td colspan="9">Nenhum barbeiro cadastrado.</td></tr>'; return; }
    body.innerHTML = itens.map(function (b) {
      var fotos = [];
      try { fotos = JSON.parse(b.foto || '[]'); } catch (e) { fotos = []; }
      return '<tr>' +
        '<td>' + b.id + '</td>' +
        '<td>' + esc(b.nome) + '</td>' +
        '<td>' + (fotos.length ? '<img src="/static/' + esc(fotos[0]) + '" alt="">' : '—') + '</td>' +
        '<td>' + esc(b.descricao || '') + '</td>' +
        '<td>' + (b.ativo ? '<span class="badge">Ativo</span>' : '<span class="badge">Inativo</span>') + '</td>' +
        '<td>' + esc(b.hora_entrada || '—') + '</td>' +
        '<td>' + esc(b.hora_saida || '—') + '</td>' +
        '<td>' + (b.servico_ids ? b.servico_ids.length : 0) + '</td>' +
        '<td class="actions">' +
          '<button class="btn btn-small" data-editar-barber="' + b.id + '">Editar</button>' +
          '<button class="btn btn-small" data-fotos-barber="' + b.id + '">Fotos</button>' +
          '<button class="btn btn-small" data-disponibilidade-barber="' + b.id + '">Disponibilidade</button>' +
          '<button class="btn btn-small" data-toggle-barber="' + b.id + '">' + (b.ativo ? 'Desativar' : 'Ativar') + '</button>' +
          '<button class="btn btn-small btn-danger" data-excluir-barber="' + b.id + '">Excluir</button>' +
        '</td></tr>';
    }).join('');

    body.querySelectorAll('[data-editar-barber]').forEach(function (btn) {
      btn.addEventListener('click', async function () { editarBarberModal(parseInt(btn.getAttribute('data-editar-barber'), 10)); });
    });
    body.querySelectorAll('[data-fotos-barber]').forEach(function (btn) {
      btn.addEventListener('click', async function () { fotosBarberModal(parseInt(btn.getAttribute('data-fotos-barber'), 10)); });
    });
    body.querySelectorAll('[data-disponibilidade-barber]').forEach(function (btn) {
      btn.addEventListener('click', async function () { disponibilidadeBarberModal(parseInt(btn.getAttribute('data-disponibilidade-barber'), 10)); });
    });
    body.querySelectorAll('[data-toggle-barber]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        var id = btn.getAttribute('data-toggle-barber');
        var r = await fetchJson('/api/admin/barbeiros');
        var b = (r.json.itens || []).filter(function (x) { return x.id == id; })[0];
        await fetchJson('/api/admin/barbeiros/' + id, {
          method: 'PUT',
          body: JSON.stringify({ nome: b.nome, descricao: b.descricao, ativo: !b.ativo, hora_entrada: b.hora_entrada, hora_saida: b.hora_saida, servico_ids: b.servico_ids || [] })
        });
        carregarBarbeiros();
      });
    });
    body.querySelectorAll('[data-excluir-barber]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        if (!confirm('Excluir este barbeiro?')) return;
        var r = await fetchJson('/api/admin/barbeiros/' + btn.getAttribute('data-excluir-barber'), { method: 'DELETE' });
        if (r.json.ok) { toast('Barbeiro excluído.'); carregarBarbeiros(); }
        else { toast(r.json.erro || 'Falha ao excluir.', true); }
      });
    });
  }

  function barberFormHtml(servicos, b) {
    b = b || { nome: '', descricao: '', hora_entrada: '', hora_saida: '', ativo: true, servico_ids: [] };
    var servicosCheck = servicos.map(function (s) {
      var checked = (b.servico_ids || []).indexOf(s.id) >= 0 ? 'checked' : '';
      return '<label><input type="checkbox" name="servico_ids" value="' + s.id + '" ' + checked + '> ' + esc(s.nome) + '</label>';
    }).join('');
    return '<div class="form-group"><label>Nome *</label><input name="nome" required value="' + esc(b.nome) + '"></div>' +
      '<div class="form-group"><label>Descrição</label><textarea name="descricao" rows="2">' + esc(b.descricao || '') + '</textarea></div>' +
      '<div class="form-row-2">' +
        '<div class="form-group"><label>Horário de entrada (vazio = abertura da empresa)</label><input name="hora_entrada" type="time" value="' + esc(b.hora_entrada || '') + '"></div>' +
        '<div class="form-group"><label>Horário de saída (vazio = fechamento da empresa)</label><input name="hora_saida" type="time" value="' + esc(b.hora_saida || '') + '"></div>' +
      '</div>' +
      '<div class="form-group"><label><input type="checkbox" name="ativo" ' + (b.ativo ? 'checked' : '') + '> Barbeiro ativo</label></div>' +
      '<div class="form-group"><label>Serviços realizados</label><div class="servicos-check">' + servicosCheck + '</div></div>';
  }

  async function novoBarberModal() {
    var servicos = await getServicos();
    var html = '<form id="novoBarberForm" class="form-card" style="max-width:100%;">' + barberFormHtml(servicos, null) +
      '<div class="form-actions"><button class="btn btn-primary" type="submit">Cadastrar barbeiro</button></div></form>';
    abrirModal('Novo barbeiro', html);
    $('novoBarberForm').addEventListener('submit', async function (e) {
      e.preventDefault();
      var r = await fetchJson('/api/admin/barbeiros', { method: 'POST', body: JSON.stringify(lerBarberForm(e.target)) });
      if (!r.json.ok) { toast(r.json.erro || 'Falha.', true); return; }
      fecharModal(); toast('Barbeiro cadastrado!'); carregarBarbeiros();
    });
  }

  async function editarBarberModal(id) {
    var servicos = await getServicos();
    var r = await fetchJson('/api/admin/barbeiros');
    var b = (r.json.itens || []).filter(function (x) { return x.id === id; })[0];
    if (!b) return;
    var html = '<form id="editarBarberForm" class="form-card" style="max-width:100%;">' + barberFormHtml(servicos, b) +
      '<div class="form-actions"><button class="btn btn-primary" type="submit">Salvar</button></div></form>';
    abrirModal('Editar barbeiro', html);
    $('editarBarberForm').addEventListener('submit', async function (e) {
      e.preventDefault();
      var r = await fetchJson('/api/admin/barbeiros/' + id, { method: 'PUT', body: JSON.stringify(lerBarberForm(e.target)) });
      if (!r.json.ok) { toast(r.json.erro || 'Falha.', true); return; }
      fecharModal(); toast('Barbeiro atualizado!'); carregarBarbeiros();
    });
  }

  function lerBarberForm(form) {
    var fd = new FormData(form);
    return {
      nome: fd.get('nome'),
      descricao: fd.get('descricao'),
      hora_entrada: fd.get('hora_entrada'),
      hora_saida: fd.get('hora_saida'),
      ativo: fd.get('ativo') !== null,
      servico_ids: fd.getAll('servico_ids').map(function (v) { return parseInt(v, 10); }),
    };
  }

  // ---- Disponibilidade por barbeiro e por dia ----
  async function disponibilidadeBarberModal(id) {
    var r = await fetchJson('/api/admin/barbeiros/' + id + '/disponibilidade');
    var semanal = r.json.semanal || [];
    var especificas = r.json.especificas || [];
    var map = {}; semanal.forEach(function (s) { map[s.dia_semana] = s; });

    var semanalRows = NOMES_DIAS.map(function (nome, i) {
      var s = map[i] || {};
      var checked = (s.ativo === 1 || s.ativo === true || s.ativo === undefined || s.ativo === null) ? 'checked' : '';
      return '<div class="form-row form-row-2 disp-sem" data-dia="' + i + '">' +
        '<label class="disp-ativo"><input type="checkbox" class="disp-sem-ativo" ' + checked + '> ' + nome + ' — disponível</label>' +
        '<input type="time" class="disp-sem-inicio" value="' + esc(s.hora_inicio || '') + '" title="Início">' +
        '<input type="time" class="disp-sem-fim" value="' + esc(s.hora_fim || '') + '" title="Fim">' +
      '</div>';
    }).join('');

    var especificasRows = especificas.map(function (e) {
      return '<div class="form-row form-row-2 disp-esp" data-data="' + esc(e.data) + '">' +
        '<span>' + esc(e.data) + '</span>' +
        '<span class="badge">' + (e.ativo ? 'disponível' : 'indisponível') + '</span>' +
        '<span class="muted">' + esc((e.hora_inicio || '') + (e.hora_fim ? '-' + e.hora_fim : '')) + '</span>' +
        '<button type="button" class="btn btn-small btn-danger" data-remover-data="' + esc(e.data) + '">Remover</button>' +
      '</div>';
    }).join('');

    var html =
      '<p class="muted">Defina a disponibilidade deste barbeiro. Data específica tem prioridade sobre a semanal; horário em branco usa o padrão da barbearia.</p>' +
      '<h4 style="margin:.8rem 0 .4rem;">Disponibilidade semanal</h4>' +
      '<div id="dispSemanal">' + semanalRows + '</div>' +
      '<div class="form-actions"><button type="button" class="btn btn-primary" id="salvarDispSemanal">Salvar semana</button></div>' +
      '<h4 style="margin:1.2rem 0 .4rem;">Datas específicas</h4>' +
      '<div id="dispEspecificas">' + (especificasRows || '<p class="muted">Nenhuma.</p>') + '</div>' +
      '<form id="addDispData" class="form-row-2" style="margin-top:.8rem;">' +
        '<input type="date" id="dispData" required>' +
        '<label class="disp-ativo"><input type="checkbox" id="dispDataAtivo" checked> disponível</label>' +
        '<input type="time" id="dispDataInicio" title="Início">' +
        '<input type="time" id="dispDataFim" title="Fim">' +
        '<button type="submit" class="btn btn-secondary">Adicionar data</button>' +
      '</form>';

    abrirModal('Disponibilidade do barbeiro', html);

    $('salvarDispSemanal').addEventListener('click', async function () {
      var semanal = Array.from(document.querySelectorAll('#dispSemanal .disp-sem')).map(function (row) {
        return {
          dia_semana: parseInt(row.getAttribute('data-dia'), 10),
          ativo: row.querySelector('.disp-sem-ativo').checked,
          hora_inicio: row.querySelector('.disp-sem-inicio').value,
          hora_fim: row.querySelector('.disp-sem-fim').value,
        };
      });
      var rr = await fetchJson('/api/admin/barbeiros/' + id + '/disponibilidade', { method: 'POST', body: JSON.stringify({ semanal: semanal }) });
      if (rr.json.ok) { toast('Semana salva!'); disponibilidadeBarberModal(id); } else { toast('Falha ao salvar.', true); }
    });

    $('addDispData').addEventListener('submit', async function (e) {
      e.preventDefault();
      var body = {
        data: $('dispData').value,
        ativo: $('dispDataAtivo').checked,
        hora_inicio: $('dispDataInicio').value,
        hora_fim: $('dispDataFim').value,
      };
      var rr = await fetchJson('/api/admin/barbeiros/' + id + '/disponibilidade/data', { method: 'POST', body: JSON.stringify(body) });
      if (rr.json.ok) { toast('Data salva!'); disponibilidadeBarberModal(id); } else { toast(rr.json.erro || 'Falha.', true); }
    });

    document.querySelectorAll('[data-remover-data]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        await fetchJson('/api/admin/barbeiros/' + id + '/disponibilidade/data?data=' + encodeURIComponent(btn.getAttribute('data-remover-data')), { method: 'DELETE' });
        toast('Data removida.'); disponibilidadeBarberModal(id);
      });
    });
  }

  async function fotosBarberModal(id) {
    var r = await fetchJson('/api/admin/barbeiros');
    var b = (r.json.itens || []).filter(function (x) { return x.id === id; })[0];
    if (!b) return;
    var fotos = [];
    try { fotos = JSON.parse(b.foto || '[]'); } catch (e) { fotos = []; }
    var html =
      '<p class="muted">Adicionar fotografias do barbeiro. Se adicionar novas, a lista é substituída.</p>' +
      '<div class="fotos-atuais" style="display:flex;gap:.5rem;flex-wrap:wrap;margin:.8rem 0;">' +
        (fotos.length ? fotos.map(function (f) { return '<img src="/static/' + esc(f) + '" alt="" style="width:70px;height:70px;object-fit:cover;border-radius:8px;">'; }).join('') : '<span class="muted">Sem fotos.</span>') +
      '</div>' +
      '<form id="fotosBarberForm"><input type="file" name="arquivos" multiple accept="image/*">' +
      '<div class="form-actions"><button class="btn btn-primary" type="submit">Enviar fotos</button></div></form>';
    abrirModal('Fotos do barbeiro', html);
    $('fotosBarberForm').addEventListener('submit', async function (e) {
      e.preventDefault();
      var fd = new FormData();
      var files = e.target.querySelector('input[type="file"]').files;
      for (var i = 0; i < files.length; i++) fd.append('arquivos', files[i]);
      var r = await fetchJson('/api/admin/barbeiros/' + id + '/fotos', { method: 'POST', body: fd });
      if (r.json.ok) { toast('Fotos enviadas!'); fecharModal(); carregarBarbeiros(); }
      else { toast('Falha no upload.', true); }
    });
  }

  // ---------------- Clientes ----------------

  async function initClientes() {
    $('clientesForm').addEventListener('submit', function (e) { e.preventDefault(); carregarClientes(); });
    await carregarClientes();
  }

  async function carregarClientes() {
    var q = $('buscaCliente').value || '';
    var r = await fetchJson('/api/admin/clientes?q=' + encodeURIComponent(q));
    var itens = r.json.itens || [];
    var body = $('clientesBody');
    if (!itens.length) { body.innerHTML = '<tr class="loading"><td colspan="8">Nenhum cliente encontrado.</td></tr>'; return; }
    body.innerHTML = itens.map(function (c) {
      var ultimo = c.ultimo ? c.ultimo.data + ' ' + c.ultimo.hora : '—';
      return '<tr>' +
        '<td>' + c.id + '</td>' +
        '<td>' + esc(c.nome) + '</td>' +
        '<td>' + esc(c.telefone || '') + '</td>' +
        '<td>' + esc(c.whatsapp || '') + '</td>' +
        '<td>' + esc(c.email || '') + '</td>' +
        '<td>' + esc(ultimo) + '</td>' +
        '<td>' + esc(c.ultimo_status || '—') + '</td>' +
        '<td class="actions"><button class="btn btn-small" data-detalhe-cliente="' + c.id + '">Ver histórico</button></td>' +
      '</tr>';
    }).join('');
    body.querySelectorAll('[data-detalhe-cliente]').forEach(function (btn) {
      btn.addEventListener('click', async function () { mostrarDetalheCliente(parseInt(btn.getAttribute('data-detalhe-cliente'), 10)); });
    });
  }

  async function mostrarDetalheCliente(id) {
    var r = await fetchJson('/api/admin/clientes/' + id);
    var c = r.json.cliente;
    var ags = r.json.agendamentos || [];
    var rows = ags.length ? ags.map(function (a) {
      return '<tr><td>' + a.id + '</td><td>' + esc(a.servico) + '</td><td>' + esc(a.barbeiro) + '</td><td>' + a.data + '</td><td>' + a.hora + '</td><td>' + statusPill(a.status) + '</td></tr>';
    }).join('') : '<tr><td colspan="6" class="muted">Sem agendamentos.</td></tr>';
    var html =
      '<p><strong>' + esc(c.nome) + '</strong> · ' + esc(c.telefone || '') + ' · ' + esc(c.whatsapp || '') + '</p>' +
      '<p class="muted" style="margin-bottom:.8rem;">' + esc(c.email || '') + ' · ' + (r.json.total || 0) + ' agendamentos</p>' +
      '<div class="table-wrap"><table class="table" style="min-width:0;"><thead><tr><th>ID</th><th>Serviço</th><th>Barbeiro</th><th>Data</th><th>Horário</th><th>Status</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
    abrirModal('Histórico de ' + c.nome, html);
  }

  // ---------------- Configurações ----------------

  var NOMES_DIAS = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'];

  async function initConfiguracoes() {
    var r = await fetchJson('/api/admin/config');
    var config = r.json.config || {};

    var ativos = (config.dias_funcionamento || []).map(Number);
    var cont = $('diaToggles');
    cont.innerHTML = NOMES_DIAS.map(function (nome, i) {
      return '<button type="button" class="dia-toggle' + (ativos.indexOf(i) >= 0 ? ' active' : '') + '" data-dia="' + i + '">' + nome + '</button>';
    }).join('');
    cont.querySelectorAll('.dia-toggle').forEach(function (btn) {
      btn.addEventListener('click', function () { btn.classList.toggle('active'); });
    });

    $('horarioAbertura').value = config.horario_abertura || '08:00';
    $('horarioFechamento').value = config.horario_fechamento || '20:00';
    $('minAdvance').value = config.horario_minimo_adiantamento_minutos || 0;
    $('futuroLimit').value = config.limite_futuros_dias || 0;
    $('cancelBefore').value = config.horario_cancelamento_antes_minutos || 0;

    renderizarPausas(config.pausas || []);
    renderizarFeriados(config.feriados || []);
    renderizarBloqueados(config.datas_bloqueadas || []);

    $('addPausa').addEventListener('click', function () { adicionarPausaRow({ inicio: '', fim: '' }); });
    $('addFeriado').addEventListener('click', function () { adicionarFeriadoRow({ data: '', descricao: '' }); });
    $('addBloqueado').addEventListener('click', function () { adicionarBloqueadoRow({ data: '', descricao: '' }); });

    $('configForm').addEventListener('submit', salvarConfig);
  }

  function renderizarPausas(pausas) {
    var cont = $('pausasList');
    cont.innerHTML = pausas.map(function (p) { return pausaRowHtml(p); }).join('');
  }
  function pausaRowHtml(p) {
    return '<div class="form-row form-row-2 pausa-row" data-row>' +
      '<input type="time" class="pausa-inicio" value="' + esc(p.inicio || '') + '">' +
      '<input type="time" class="pausa-fim" value="' + esc(p.fim || '') + '">' +
      '<button type="button" class="btn btn-small btn-danger" data-remover-row>Remover</button></div>';
  }
  function adicionarPausaRow(p) { $('pausasList').insertAdjacentHTML('beforeend', pausaRowHtml(p)); }

  function renderizarFeriados(feriados) {
    var cont = $('feriadosList');
    cont.innerHTML = feriados.map(function (f) { return feriadoRowHtml(f); }).join('');
  }
  function feriadoRowHtml(f) {
    return '<div class="form-row form-row-2 feriado-row" data-row>' +
      '<input type="date" class="feriado-data" value="' + esc(f.data || '') + '">' +
      '<input type="text" class="feriado-descricao" placeholder="Descrição" value="' + esc(f.descricao || '') + '">' +
      '<button type="button" class="btn btn-small btn-danger" data-remover-row>Remover</button></div>';
  }
  function adicionarFeriadoRow(f) { $('feriadosList').insertAdjacentHTML('beforeend', feriadoRowHtml(f)); }

  function renderizarBloqueados(bloqueados) {
    var cont = $('bloqueadosList');
    cont.innerHTML = bloqueados.map(function (f) { return bloqueadoRowHtml(f); }).join('');
  }
  function bloqueadoRowHtml(f) {
    return '<div class="form-row form-row-2 bloqueado-row" data-row>' +
      '<input type="date" class="bloqueado-data" value="' + esc(f.data || '') + '">' +
      '<input type="text" class="bloqueado-descricao" placeholder="Motivo" value="' + esc(f.descricao || '') + '">' +
      '<button type="button" class="btn btn-small btn-danger" data-remover-row>Remover</button></div>';
  }
  function adicionarBloqueadoRow(f) { $('bloqueadosList').insertAdjacentHTML('beforeend', bloqueadoRowHtml(f)); }

  async function salvarConfig(e) {
    e.preventDefault();
    var diasFuncionamento = Array.from(document.querySelectorAll('.dia-toggle.active')).map(function (b) { return parseInt(b.getAttribute('data-dia'), 10); });
    var pausas = Array.from(document.querySelectorAll('.pausa-row')).map(function (row) {
      return { inicio: row.querySelector('.pausa-inicio').value, fim: row.querySelector('.pausa-fim').value };
    }).filter(function (p) { return p.inicio && p.fim; });
    var feriados = Array.from(document.querySelectorAll('.feriado-row')).map(function (row) {
      return { data: row.querySelector('.feriado-data').value, descricao: (row.querySelector('.feriado-descricao') || {}).value || '' };
    }).filter(function (f) { return f.data; });
    var datas_bloqueadas = Array.from(document.querySelectorAll('.bloqueado-row')).map(function (row) {
      return { data: row.querySelector('.bloqueado-data').value, descricao: (row.querySelector('.bloqueado-descricao') || {}).value || '' };
    }).filter(function (f) { return f.data; });

    var config = {
      dias_funcionamento: diasFuncionamento,
      horario_abertura: $('horarioAbertura').value,
      horario_fechamento: $('horarioFechamento').value,
      pausas: pausas,
      feriados: feriados,
      datas_bloqueadas: datas_bloqueadas,
      horario_minimo_adiantamento_minutos: parseInt($('minAdvance').value, 10) || 0,
      limite_futuros_dias: parseInt($('futuroLimit').value, 10) || 0,
      horario_cancelamento_antes_minutos: parseInt($('cancelBefore').value, 10) || 0,
    };

    var r = await fetchJson('/api/admin/config', { method: 'POST', body: JSON.stringify(config) });
    if (r.json.ok) {
      var msg = $('configMsg'); msg.textContent = 'Configurações salvas!'; msg.hidden = false;
      toast('Configurações salvas!');
    } else {
      toast((r.json.erros || ['Falha ao salvar.']).join(' '), true);
    }
  }

  // ---------------- Notificações ----------------

  function initNotificacoes() {
    var btn = $('marcarTodasLidas');
    if (btn) btn.addEventListener('click', async function () {
      await fetchJson('/api/admin/notificacoes/marcar-todas-lidas', { method: 'POST' });
      refreshNotificacoes(); toast('Todas as notificações marcadas como lidas.');
    });
  }

  // ---------------- Removal delegation ----------------

  function bindRemocao() {
    document.addEventListener('click', function (e) {
      if (e.target && e.target.matches && e.target.matches('[data-remover-row]')) {
        var row = e.target.closest('[data-row]');
        if (row) row.remove();
      }
    });
  }

  // ---------------- Boot ----------------

  document.addEventListener('DOMContentLoaded', function () {
    if ($('notifBell')) $('notifBell').addEventListener('click', function () { window.location.href = '/painel/notificacoes'; });
    if ($('painelModalClose')) $('painelModalClose').addEventListener('click', fecharModal);
    if ($('painelModalBackdrop')) $('painelModalBackdrop').addEventListener('click', fecharModal);
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') fecharModal(); });
    bindRemocao();
    refreshNotificacoes();

    var el = document.querySelector('[data-painel-page]');
    var pagina = el ? el.getAttribute('data-painel-page') : '';
    if (pagina === 'agendamentos') initAgendamentos();
    else if (pagina === 'servicos') initServicos();
    else if (pagina === 'barbeiros') initBarbeiros();
    else if (pagina === 'clientes') initClientes();
    else if (pagina === 'configuracoes') initConfiguracoes();
    else if (pagina === 'notificacoes') initNotificacoes();
  });
})();
