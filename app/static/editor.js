// Editor de formulários. O estado vive em `form`; a tela é redesenhada a partir dele.
// Só usa textContent/value, nunca innerHTML, para o texto do usuário não virar HTML.
(() => {
  const raiz = document.getElementById("editor");
  const form = JSON.parse(document.getElementById("dados").textContent);
  const TIPOS = JSON.parse(document.getElementById("tipos").textContent);
  const COM_OPCOES = ["multipla", "caixas", "lista"];
  const COM_SALTO = ["multipla", "lista"];
  // Grupos da barra de tipos: tr("Texto"), tr("Escolha"), tr("Dados pessoais"), tr("Outros")
  let alterado = false;
  let arrastada = null;

  function el(tag, atributos = {}, ...filhos) {
    const no = document.createElement(tag);
    for (const [chave, valor] of Object.entries(atributos)) {
      if (chave.startsWith("on")) no.addEventListener(chave.slice(2), valor);
      else if (chave in no) no[chave] = valor;
      else no.setAttribute(chave, valor);
    }
    no.append(...filhos.filter((f) => f !== null));
    return no;
  }

  function mudou() {
    alterado = true;
    document.getElementById("estado").textContent = tr("Alterações não salvas");
  }

  function campo(rotulo, objeto, chave, extra = {}) {
    const tag = extra.tag || "input";
    delete extra.tag;
    const entrada = el(tag, {
      ...extra,
      value: objeto[chave] ?? "",
      oninput: (e) => { objeto[chave] = e.target.value; mudou(); },
    });
    return el("label", {}, rotulo, entrada);
  }

  function marcar(rotulo, objeto, chave, extra = {}) {
    const entrada = el("input", {
      type: "checkbox", checked: Boolean(objeto[chave]), ...extra,
      onchange: (e) => { objeto[chave] = e.target.checked; mudou(); },
    });
    return el("label", { className: "caixa" }, entrada, el("span", {}, rotulo));
  }

  const botao = (texto, acao, classe = "link") =>
    el("button", { type: "button", className: classe, onclick: acao }, texto);

  function redesenhar() {
    mudou();
    desenhar();
  }

  function mover(lista, de, para) {
    if (para < 0 || para >= lista.length) return;
    lista.splice(para, 0, ...lista.splice(de, 1));
    redesenhar();
  }

  // Ao mexer nas seções, os saltos (guardados por posição) precisam acompanhar.
  function reindexarSecoes(mudanca) {
    const antes = [...form.secoes];
    mudanca();
    for (const secao of form.secoes) {
      for (const p of secao.perguntas) {
        for (const [opcao, alvo] of Object.entries(p.config.saltos || {})) {
          if (alvo === "fim") continue;
          const novo = form.secoes.indexOf(antes[alvo]);
          if (novo < 0) delete p.config.saltos[opcao];
          else p.config.saltos[opcao] = novo;
        }
      }
    }
    redesenhar();
  }

  function opcoes(p, indiceSecao) {
    const config = p.config;
    config.opcoes ||= [tr("Opção {n}", { n: 1 })];
    config.saltos ||= {};
    const caixa = el("div");
    config.opcoes.forEach((texto, i) => {
      let anterior = texto;
      const entrada = el("input", {
        value: texto, maxLength: 200, "aria-label": tr("Opção {n}", { n: i + 1 }),
        oninput: (e) => {
          config.opcoes[i] = e.target.value;
          if (anterior in config.saltos) {
            config.saltos[e.target.value] = config.saltos[anterior];
            delete config.saltos[anterior];
          }
          anterior = e.target.value;
          mudou();
        },
      });
      let salto = null;
      if (COM_SALTO.includes(p.tipo) && form.secoes.length > 1) {
        salto = el("select", {
          "aria-label": tr("Depois desta opção"),
          onchange: (e) => {
            const v = e.target.value;
            if (v === "") delete config.saltos[anterior];
            else config.saltos[anterior] = v === "fim" ? "fim" : Number(v);
            mudou();
          },
        }, el("option", { value: "" }, tr("Seguir para a próxima")));
        form.secoes.forEach((s, n) => {
          if (n > indiceSecao) salto.append(el("option", { value: n }, tr("Ir para seção {n}", { n: n + 1 })));
        });
        salto.append(el("option", { value: "fim" }, tr("Ir para o envio")));
        salto.value = String(config.saltos[texto] ?? "");
      }
      caixa.append(el("div", { className: "opcao" }, entrada, salto,
        botao(tr("Remover"), () => {
          delete config.saltos[config.opcoes[i]];
          config.opcoes.splice(i, 1);
          redesenhar();
        }, "link perigo")));
    });
    caixa.append(botao("+ " + tr("Opção"), () => {
      config.opcoes.push(tr("Opção {n}", { n: config.opcoes.length + 1 }));
      redesenhar();
    }));
    if (p.tipo !== "lista") caixa.append(marcar(tr('Incluir a opção "Outra" (quem responde escreve)'), config, "outra"));
    return caixa;
  }

  const podeAnexar = raiz.dataset.anexos === "1";

  function imagemDaPergunta(p) {
    const caixa = el("div", { className: "linha" });
    if (p.imagem_url) {
      caixa.append(el("img", { className: "imagem-pergunta", src: p.imagem_url, alt: tr("Imagem da pergunta") }),
        botao(tr("Remover imagem"), () => {
          delete p.config.imagem;
          p.imagem_url = null;
          redesenhar();
        }, "link perigo"));
      return caixa;
    }
    const arquivo = el("input", {
      type: "file", accept: "image/png,image/jpeg,image/webp", hidden: true,
      onchange: async () => {
        const corpo = new FormData();
        corpo.append("imagem", arquivo.files[0]);
        try {
          const resposta = await fetch(raiz.dataset.imagem, {
            method: "POST", headers: { "X-CSRF-Token": raiz.dataset.csrf }, body: corpo,
          });
          if (!resposta.ok) {
            const falha = await resposta.json().catch(() => ({}));
            throw new Error(falha.erro || tr("O envio é grande demais."));
          }
          const dados = await resposta.json();
          p.config.imagem = dados.id;
          p.imagem_url = dados.url;
          redesenhar();
        } catch (erro) {
          alert(erro.message);
        }
      },
    });
    caixa.append(botao("+ " + tr("Imagem"), () => arquivo.click()), arquivo);
    return caixa;
  }

  function cartaoPergunta(secao, indiceSecao, p, i) {
    const tipo = el("select", {
      onchange: (e) => { p.tipo = e.target.value; redesenhar(); },
    });
    for (const [valor, nome] of Object.entries(TIPOS)) {
      tipo.append(el("option", { value: valor, disabled: valor === "anexo" && !podeAnexar && p.tipo !== "anexo" }, nome));
    }
    tipo.value = p.tipo;

    let extras = null;
    if (COM_OPCOES.includes(p.tipo)) extras = opcoes(p, indiceSecao);
    else if (p.tipo === "numero") {
      extras = el("div", { className: "linha" },
        campo(tr("Mínimo"), p.config, "minimo", { type: "number", step: "any" }),
        campo(tr("Máximo"), p.config, "maximo", { type: "number", step: "any" }));
    } else if (p.tipo === "curta" || p.tipo === "paragrafo") {
      extras = campo(tr("Tamanho máximo (caracteres)"), p.config, "tamanho_maximo",
        { type: "number", min: 1, max: 5000 });
    }

    const alca = el("span", { className: "alca", title: tr("Arraste para reordenar") }, "⠿");
    const cartao = el("div", { className: "cartao pergunta-editor" },
      el("div", { className: "linha entre" }, alca,
        el("span", { className: "linha" },
          botao("↑", () => mover(secao.perguntas, i, i - 1)),
          botao("↓", () => mover(secao.perguntas, i, i + 1)),
          botao(tr("Excluir"), () => {
            if (p.id && !confirm(tr("Excluir a pergunta apaga também as respostas dela. Continuar?"))) return;
            secao.perguntas.splice(i, 1);
            redesenhar();
          }, "link perigo"))),
      campo(tr("Enunciado"), p, "titulo", { maxLength: 300 }),
      el("label", {}, tr("Tipo"), tipo),
      extras,
      imagemDaPergunta(p),
      marcar(tr("Obrigatória"), p, "obrigatoria"));

    // Só arrasta pela alça, para não atrapalhar a seleção de texto nos campos.
    alca.addEventListener("pointerdown", () => { cartao.draggable = true; });
    cartao.addEventListener("dragstart", (e) => {
      arrastada = p;
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", "");
      cartao.classList.add("arrastando");
    });
    cartao.addEventListener("dragend", () => {
      arrastada = null;
      cartao.draggable = false;
      cartao.classList.remove("arrastando");
    });
    cartao.addEventListener("drop", (e) => soltar(e, secao, i));
    return cartao;
  }

  function soltar(e, destino, posicao) {
    if (!arrastada) return;
    e.preventDefault();
    e.stopPropagation();
    for (const s of form.secoes) {
      const i = s.perguntas.indexOf(arrastada);
      if (i >= 0) s.perguntas.splice(i, 1);
    }
    destino.perguntas.splice(posicao, 0, arrastada);
    redesenhar();
  }

  // Um botão por tipo de pergunta, agrupados para achar rápido.
  const GRUPOS = [
    ["Texto", ["curta", "paragrafo"]],
    ["Escolha", ["multipla", "caixas", "lista", "escala"]],
    ["Dados pessoais", ["cpf", "email", "telefone", "endereco"]],
    ["Outros", ["data", "numero", "anexo"]],
  ];

  function barraDeTipos(secao) {
    const barra = el("div", { className: "tipos" }, el("b", {}, tr("Adicionar pergunta")));
    for (const [grupo, tipos] of GRUPOS) {
      const linha = el("div", { className: "linha" }, el("span", { className: "nota" }, tr(grupo)));
      for (const tipo of tipos) {
        const bloqueado = tipo === "anexo" && !podeAnexar;
        linha.append(el("button", {
          type: "button", className: "botao claro pequeno", disabled: bloqueado,
          onclick: () => {
            secao.perguntas.push({ id: null, tipo, titulo: "", obrigatoria: false, config: {} });
            redesenhar();
          },
        }, "+ " + TIPOS[tipo] + (bloqueado ? " 🔒 " + tr("plano Profissional") : "")));
      }
      barra.append(linha);
    }
    return barra;
  }

  function blocoSecao(secao, n) {
    const bloco = el("section", { className: "secao-editor" },
      el("div", { className: "linha entre" },
        el("b", {}, tr("Seção {n}", { n: n + 1 })),
        form.secoes.length > 1 ? el("span", { className: "linha" },
          botao("↑", () => reindexarSecoes(() => { if (n > 0) [form.secoes[n - 1], form.secoes[n]] = [secao, form.secoes[n - 1]]; })),
          botao("↓", () => reindexarSecoes(() => { if (n < form.secoes.length - 1) [form.secoes[n + 1], form.secoes[n]] = [secao, form.secoes[n + 1]]; })),
          botao(tr("Excluir seção"), () => {
            if (!confirm(tr("Excluir a seção, as perguntas dela e as respostas dessas perguntas?"))) return;
            reindexarSecoes(() => form.secoes.splice(n, 1));
          }, "link perigo")) : null),
      campo(tr("Título da seção (opcional)"), secao, "titulo", { maxLength: 200 }),
      campo(tr("Descrição da seção"), secao, "descricao", { tag: "textarea", rows: 2 }));
    secao.perguntas.forEach((p, i) => bloco.append(cartaoPergunta(secao, n, p, i)));
    bloco.append(barraDeTipos(secao));
    bloco.addEventListener("dragover", (e) => { if (arrastada) e.preventDefault(); });
    bloco.addEventListener("drop", (e) => soltar(e, secao, secao.perguntas.length));
    return bloco;
  }

  function desenhar() {
    const emailBloqueado = raiz.dataset.avisoEmail !== "1" && !form.avisar_email;
    raiz.replaceChildren(
      el("div", { className: "cartao" },
        campo(tr("Título do formulário"), form, "titulo", { maxLength: 200 }),
        campo(tr("Descrição"), form, "descricao", { tag: "textarea", rows: 3 }),
        campo(tr("Mensagem de agradecimento"), form, "mensagem_final", { tag: "textarea", rows: 2 }),
        el("div", { className: "linha" },
          campo(tr("Cor"), form, "cor", { type: "color" }),
          campo(tr("Encerrar em (opcional)"), form, "encerra_em", { type: "datetime-local" })),
        marcar(tr("Uma resposta por pessoa"), form, "uma_resposta"),
        marcar(emailBloqueado ? tr("Avisar por e-mail (planos pagos)") : tr("Avisar a equipe por e-mail a cada resposta"),
          form, "avisar_email", { disabled: emailBloqueado })),
      ...form.secoes.map(blocoSecao),
      botao("+ " + tr("Seção"), () => {
        form.secoes.push({ titulo: "", descricao: "", perguntas: [] });
        redesenhar();
      }, "botao claro"));
  }

  async function salvar() {
    const estado = document.getElementById("estado");
    estado.textContent = tr("Salvando…");
    try {
      const resposta = await fetch(raiz.dataset.salvar, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": raiz.dataset.csrf },
        body: JSON.stringify(form),
      });
      const corpo = await resposta.json();
      if (!resposta.ok) throw new Error(corpo.erro);
      alterado = false;
      location.reload(); // traz os ids das perguntas novas e a nova versão
    } catch (erro) {
      estado.textContent = tr("Não salvou: {motivo}", { motivo: erro.message });
      alert(estado.textContent);
    }
  }

  document.getElementById("salvar").addEventListener("click", salvar);
  document.querySelector("[data-exige-salvo]").addEventListener("submit", (e) => {
    if (alterado) {
      e.preventDefault();
      alert(tr("Salve o formulário antes de trocar a imagem."));
    }
  });
  window.addEventListener("beforeunload", (e) => { if (alterado) e.preventDefault(); });
  desenhar();
})();
