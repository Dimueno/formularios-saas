// Paginação por seções e regra de salto. O servidor revalida tudo (servicos/validacao.py).
(() => {
  const form = document.getElementById("resposta");
  const secoes = [...form.querySelectorAll(".secao")];
  const [voltar, avancar, enviar] = ["voltar", "avancar", "enviar"].map((id) => document.getElementById(id));
  const caminho = [0];

  const atual = () => caminho[caminho.length - 1];

  function proxima(indice) {
    let destino = indice + 1;
    for (const p of secoes[indice].querySelectorAll("[data-saltos]")) {
      const saltos = JSON.parse(p.dataset.saltos);
      const campo = p.querySelector("input:checked, select");
      const escolha = campo?.value;
      if (escolha && Object.hasOwn(saltos, escolha)) {
        destino = saltos[escolha] === "fim" ? secoes.length : Math.max(saltos[escolha], indice + 1);
      }
    }
    return Math.min(destino, secoes.length);
  }

  function validar(secao) {
    let primeiro = null;
    for (const p of secao.querySelectorAll(".pergunta")) {
      const campos = [...p.querySelectorAll("input:not(.outra-texto), select, textarea")];
      const preenchida = campos.some((c) =>
        c.type === "radio" || c.type === "checkbox" ? c.checked : c.value.trim() !== "");
      let erro = "";
      if (!preenchida && p.dataset.obrigatoria === "1") erro = window.tr("Esta pergunta é obrigatória.");
      else if (preenchida && p.dataset.tipo === "endereco"
        && campos.some((c) => c.dataset.campo !== "complemento" && !c.value.trim())) {
        erro = window.tr("Preencha o endereço completo (use S/N se não houver número).");
      } else if (p.querySelector("[value=__outra__]:checked") && !p.querySelector(".outra-texto").value.trim()) {
        erro = window.tr("Escreva qual é a outra opção.");
      } else if (p.querySelector("[data-anexo]")?.files[0]?.size > 5 * 1024 * 1024) {
        erro = window.tr("O arquivo deve ter no máximo 5 MB.");
      } else {
        // Mensagens próprias: as do navegador não acompanham o idioma escolhido.
        const invalido = campos.find((c) => !c.checkValidity());
        if (invalido?.type === "email") erro = window.tr("Informe um e-mail válido.");
        else if (invalido?.type === "number") erro = window.tr("Número fora do intervalo permitido.");
        else if (invalido) erro = window.tr("Valor inválido.");
      }
      p.querySelector(".erro-campo").textContent = erro;
      p.classList.toggle("com-erro", Boolean(erro));
      if (erro) primeiro ||= p;
    }
    primeiro?.scrollIntoView({ block: "center" });
    return !primeiro;
  }

  function mostrar() {
    secoes.forEach((s, i) => { s.hidden = i !== atual(); });
    const ultima = proxima(atual()) >= secoes.length;
    voltar.hidden = caminho.length === 1;
    avancar.hidden = ultima;
    enviar.hidden = !ultima;
  }

  function seguir() {
    if (!validar(secoes[atual()])) return;
    caminho.push(proxima(atual()));
    mostrar();
    window.scrollTo(0, 0);
  }

  avancar.addEventListener("click", seguir);
  voltar.addEventListener("click", () => { caminho.pop(); mostrar(); });
  form.addEventListener("change", mostrar);
  form.addEventListener("submit", (e) => {
    if (proxima(atual()) < secoes.length) { // Enter no meio do formulário
      e.preventDefault();
      seguir();
    } else if (form.hasAttribute("data-previa") || !validar(secoes[atual()])) {
      e.preventDefault();
    } else {
      enviar.disabled = true;
    }
  });

  // Se o servidor devolveu erros, abre a seção do primeiro.
  const comErro = form.querySelector(".com-erro")?.closest(".secao");
  if (comErro) {
    const alvo = Number(comErro.dataset.indice);
    while (atual() < alvo) caminho.push(Math.min(proxima(atual()), alvo));
  }
  mostrar();
})();
