
// Fallback de imagem sem atributo inline (evita problemas de aspas em strings JS)
document.addEventListener('error', function (e) {
  var t = e.target;
  if (t && t.tagName === 'IMG' && t.getAttribute('data-fallback') !== '1') {
    t.setAttribute('data-fallback', '1');
    t.src = '/static/img/placeholder.png';
  }
}, true);
/* B&L Barbershop — public booking wizard (painel de agendamento do cliente) */

(function () {
  'use strict';

  var estado = {
    servico: null,
    barbeiro: null,
    data: null,
    hora: null,
    nome: '',
    telefone: '',
    whatsapp: '',
    email: '',
    observacao: '',
  };

  var TOTAL_PASSOS = 5;
  var passoAtual = 1;
  var servicosCatalogo = [];
  var horariosDisponiveis = [];

  var $ = function (id) { return document.getElementById(id); };

  function esc(s) {
    return String(s === null || s === undefined ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function digits(s) { return String(s || '').replace(/\D/g, ''); }

  function money(v) {
    var n = Number(v || 0);
    return 'R$ ' + n.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  var DIAS_SEMANA = ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado'];
  function formatoData(iso) {
    if (!iso) return '';
    var p = iso.split('-');
    var dt = new Date(iso + 'T00:00:00');
    var dia = DIAS_SEMANA[isNaN(dt.getDay()) ? 0 : dt.getDay()];
    return dia + ', ' + p[2] + '/' + p[1] + '/' + p[0];
  }

  function hojeISO() {
    var d = new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }

  function isoMaisDias(iso, n) {
    var d = new Date(iso + 'T00:00:00');
    d.setDate(d.getDate() + n);
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }

  function getConteudo() { return $('passoContent'); }

  // ---------- Rendering ----------

  function renderizar() {
    var conteudo = getConteudo();
    conteudo.innerHTML = '';
    // garante que o conteúdo fique VISÍVEL: não deixar .fade-in sem .visible
    conteudo.classList.remove('fade-in');
    conteudo.classList.add('visible');
    conteudo.style.opacity = '1';
    conteudo.style.transform = 'none';

    var pct = Math.round((passoAtual / TOTAL_PASSOS) * 100);
    $('wizardFill').style.width = pct + '%';
    $('wizardLabel').textContent = 'Passo ' + passoAtual + ' de ' + TOTAL_PASSOS;

    switch (passoAtual) {
      case 1: passoServico(); break;
      case 2: passoBarbeiro(); break;
      case 3: passoData(); break;
      case 4: passoHorario(); break;
      case 5: passoDados(); break;
    }
  }

  function setAcoes(html) { $('wizardActions').innerHTML = html; }

  // ---------- Step 1: serviço ----------

  async function passoServico() {
    var el = getConteudo();
    el.innerHTML = '<h2>Escolha um serviço</h2><div class="center-msg">Carregando…</div>';
    setAcoes('<span></span><span></span>');
    try {
      var res = await fetch('/api/publico/servicos');
      var json = await res.json();
      servicosCatalogo = json.itens || [];
      if (!servicosCatalogo.length) {
        el.innerHTML = '<h2>Escolha um serviço</h2><p class="muted">Não há serviços disponíveis no momento.</p>';
        return;
      }
      el.innerHTML =
        '<h2>Escolha um serviço</h2>' +
        '<p class="muted">Os preços e durações abaixo são os serviços da barbearia.</p>' +
        '<div class="btn-card-grid">' +
        servicosCatalogo.map(function (s) {
          var img = s.fotos && s.fotos[0] ? '<img src="/static/' + esc(s.fotos[0]) + '" alt="">' : '';
          return '<button type="button" class="btn-card" data-servico-id="' + s.id + '">' +
            img +
            '<strong>' + esc(s.nome) + '</strong>' +
            '<span>' + money(s.preco) + ' · ' + s.duracao_min + ' min</span>' +
            (s.descricao ? '<span class="desc">' + esc(s.descricao) + '</span>' : '') +
            '</button>';
        }).join('') +
        '</div>';
      el.querySelectorAll('[data-servico-id]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var id = parseInt(btn.getAttribute('data-servico-id'), 10);
          estado.servico = servicosCatalogo.filter(function (s) { return s.id === id; })[0] || null;
          estado.hora = null;
          estado.barbeiro = null;
          estado.data = null;
          if (estado.servico) { passoAtual = 2; renderizar(); }
        });
      });
    } catch (e) {
      el.innerHTML = '<h2>Escolha um serviço</h2><p class="muted">Não foi possível carregar os serviços. Tente novamente.</p>';
    }
  }

  // ---------- Step 2: barbeiro ----------

  async function passoBarbeiro() {
    var el = getConteudo();
    el.innerHTML = '<h2>Escolha o barbeiro</h2><div class="center-msg">Carregando…</div>';
    setAcoes(
      '<button type="button" class="btn" id="wizVoltar">← Anterior</button><span></span>'
    );
    $('wizVoltar').addEventListener('click', function () { passoAtual = 1; renderizar(); });
    try {
      var res = await fetch('/api/publico/barbeiros?servico_id=' + estado.servico.id);
      var json = await res.json();
      var barbeiros = json.itens || [];
      if (!barbeiros.length) {
        el.innerHTML = '<h2>Escolha o barbeiro</h2><p class="muted">Nenhum barbeiro realiza esse serviço.</p>';
        return;
      }
      el.innerHTML =
        '<h2>Escolha o barbeiro</h2>' +
        '<p class="muted">Serviço escolhido: <strong>' + esc(estado.servico.nome) + '</strong></p>' +
        '<div class="btn-card-grid">' +
        barbeiros.map(function (b) {
          var img = b.fotos && b.fotos[0] ? '<img src="/static/' + esc(b.fotos[0]) + '" alt="">' : '';
          return '<button type="button" class="btn-card" data-barber-id="' + b.id + '">' +
            img + '<strong>' + esc(b.nome) + '</strong>' +
            (b.servicos && b.servicos.length ? '<span>' + esc(b.servicos.slice(0, 4).join(' · ')) + '</span>' : '') +
            '</button>';
        }).join('') +
        '</div>';
      el.querySelectorAll('[data-barber-id]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var id = parseInt(btn.getAttribute('data-barber-id'), 10);
          estado.barbeiro = barbeiros.filter(function (b) { return b.id === id; })[0] || null;
          estado.data = null; estado.hora = null;
          if (estado.barbeiro) { passoAtual = 3; renderizar(); }
        });
      });
    } catch (e) {
      el.innerHTML = '<h2>Escolha o barbeiro</h2><p class="muted">Não foi possível carregar os barbeiros.</p>';
    }
  }

  // ---------- Step 3: data ----------

  function passoData() {
    var el = getConteudo();
    var hoje = hojeISO();
    var dias = [];
    for (var i = 0; i < 14; i++) dias.push(isoMaisDias(hoje, i));
    var daysShort = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'];
    el.innerHTML =
      '<h2>Escolha a data</h2>' +
      '<p class="muted">Barbeiro: <strong>' + esc(estado.barbeiro.nome) + '</strong></p>' +
      '<div class="dates-grid" id="datesGrid">' +
      dias.map(function (d) {
        var dt = new Date(d + 'T00:00:00');
        return '<button type="button" class="date-btn" data-data="' + d + '">' +
          '<span class="dayname">' + daysShort[dt.getDay()] + '</span>' +
          '<span class="daynum">' + parseInt(d.slice(8, 10), 10) + '</span>' +
          '<span class="dayname">' + d.slice(5, 7) + '</span>' +
          '</button>';
      }).join('') +
      '</div>' +
      '<p class="muted" id="dataMsg" style="margin-top:.8rem;"></p>';
    setAcoes('<button type="button" class="btn" id="wizVoltar">← Anterior</button><span></span>');
    $('wizVoltar').addEventListener('click', function () { passoAtual = 2; renderizar(); });
    el.querySelectorAll('.date-btn').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        var data = btn.getAttribute('data-data');
        var msg = $('dataMsg');
        msg.textContent = 'Verificando horários…';
        try {
          var res = await fetch('/api/cliente/horarios?barber_id=' + estado.barbeiro.id +
            '&servico_id=' + estado.servico.id + '&data=' + data);
          var json = await res.json();
          var slots = json.horarios || [];
          var livres = slots.filter(function (s) { return s.disponivel; });
          if (json.fechado || !livres.length) {
            msg.textContent = json.fechado
              ? 'A barbearia não funciona neste dia. Escolha outra data.'
              : 'Nenhum horário disponível nesta data. Escolha outra data.';
            estado.data = null;
            return;
          }
          estado.data = data;
          estado.hora = null;
          horariosDisponiveis = slots;
          passoAtual = 4;
          renderizar();
        } catch (e) {
          msg.textContent = 'Não foi possível verificar. Tente novamente.';
        }
      });
    });
  }

  // ---------- Step 4: horário ----------

  function passoHorario() {
    var el = getConteudo();
    var livres = horariosDisponiveis.filter(function (s) { return s.disponivel; });
    el.innerHTML =
      '<h2>Escolha o horário</h2>' +
      '<p class="muted"><strong>' + esc(formatoData(estado.data)) + '</strong> · ' +
        esc(estado.servico.nome) + ' · ' + esc(estado.barbeiro.nome) + '</p>' +
      '<div class="slots-grid">' +
      horariosDisponiveis.map(function (s) {
        return '<button type="button" class="slot-btn' + (s.disponivel ? '' : ' disabled') + '" ' +
          (s.disponivel ? '' : 'disabled') + ' data-hora="' + s.hora + '">' + s.hora + '</button>';
      }).join('') +
      '</div>' +
      (livres.length ? '' : '<p class="muted">Nenhum horário disponível.</p>');
    setAcoes('<button type="button" class="btn" id="wizVoltar">← Anterior</button><span></span>');
    $('wizVoltar').addEventListener('click', function () { passoAtual = 3; renderizar(); });
    el.querySelectorAll('.slot-btn:not(.disabled)').forEach(function (btn) {
      btn.addEventListener('click', function () {
        estado.hora = btn.getAttribute('data-hora');
        passoAtual = 5;
        renderizar();
      });
    });
  }

  // ---------- Step 5: dados + confirmação ----------

  function passoDados() {
    var el = getConteudo();
    el.innerHTML =
      '<h2>Seus dados</h2>' +
      '<p class="muted">Quase lá! Informe seus dados para confirmar o agendamento.</p>' +
      '<form class="wiz-form" id="wizForm">' +
        '<div class="form-row-2">' +
          '<div><label>Nome completo *</label><input name="nome" id="nome" required placeholder="Seu nome"></div>' +
          '<div><label>Telefone *</label><input name="telefone" id="telefone" required placeholder="(63) 99999-9999"></div>' +
        '</div>' +
        '<div class="form-row-2">' +
          '<div><label>WhatsApp</label><input name="whatsapp" id="whatsapp" placeholder="(63) 99999-9999"></div>' +
          '<div><label>E-mail</label><input name="email" id="email" type="email" placeholder="voce@email.com"></div>' +
        '</div>' +
        '<div><label>Observações</label><textarea name="observacao" id="observacao" rows="2" maxlength="280" placeholder="Algo que devemos saber?"></textarea></div>' +
        '<div class="wiz-resumo" style="border:1px solid var(--border);border-radius:12px;padding:1rem;background:var(--card);">' +
          '<strong>Resumo</strong>' +
          '<div class="muted" style="font-size:.9rem;margin-top:.4rem;">' +
            esc(estado.servico.nome) + ' · ' + money(estado.servico.preco) + '<br>' +
            esc(estado.barbeiro.nome) + '<br>' +
            esc(formatoData(estado.data)) + ' · ' + esc(estado.hora) +
          '</div>' +
        '</div>' +
        '<p class="muted" id="wizErro" style="color:#f97316;"></p>' +
      '</form>';
    setAcoes(
      '<button type="button" class="btn" id="wizVoltar">← Anterior</button>' +
      '<button type="button" class="btn btn-primary" id="wizConfirmar">Confirmar agendamento</button>'
    );
    $('wizVoltar').addEventListener('click', function () { passoAtual = 4; renderizar(); });
    $('wizConfirmar').addEventListener('click', enviarAgendamento);
  }

  function dadosForm() {
    var get = function (id) { return ($(id) || {}).value || ''; };
    estado.nome = get('nome').trim();
    estado.telefone = digits(get('telefone'));
    estado.whatsapp = digits(get('whatsapp')) || estado.telefone;
    estado.email = get('email').trim();
    estado.observacao = get('observacao').trim();
  }

  async function enviarAgendamento() {
    dadosForm();
    var erro = $('wizErro');
    erro.textContent = '';
    if (estado.nome.length < 2) { erro.textContent = 'Informe seu nome completo.'; return; }
    if (estado.telefone.length < 10) { erro.textContent = 'Informe um telefone válido com DDD.'; return; }
    var btn = $('wizConfirmar');
    btn.disabled = true; btn.textContent = 'Confirmando…';
    try {
      var res = await fetch('/api/agendar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          nome: estado.nome,
          telefone: estado.telefone,
          whatsapp: estado.whatsapp,
          email: estado.email,
          observacao: estado.observacao,
          servico_id: estado.servico.id,
          barbeiro_id: estado.barbeiro.id,
          data: estado.data,
          hora: estado.hora,
        }),
      });
      var json = await res.json();
      if (!json.ok) {
        erro.textContent = (json.erros || [json.erro || 'Não foi possível confirmar. Tente novamente.']).join(' ');
        btn.disabled = false; btn.textContent = 'Confirmar agendamento';
        return;
      }
      window.location.href = '/confirmacao/' + json.agendamento.id;
    } catch (e) {
      erro.textContent = 'Erro de conexão. Tente novamente.';
      btn.disabled = false; btn.textContent = 'Confirmar agendamento';
    }
  }

  // ---------- boot ----------

  document.addEventListener('DOMContentLoaded', renderizar);
})();
