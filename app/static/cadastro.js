// Máscaras de CPF, telefone e CEP, e preenchimento do endereço pelo CEP.
(() => {
  const mascaras = {
    cpf: (d) => d.slice(0, 11).replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2"),
    telefone: (d) => d.slice(0, 11).replace(/^(\d{2})(\d)/, "($1) $2").replace(/(\d{4,5})(\d{4})$/, "$1-$2"),
    cep: (d) => d.slice(0, 8).replace(/^(\d{5})(\d)/, "$1-$2"),
  };
  const aplicar = (campo) => { campo.value = mascaras[campo.dataset.mascara](campo.value.replace(/\D/g, "")); };
  for (const campo of document.querySelectorAll("[data-mascara]")) {
    aplicar(campo);
    campo.addEventListener("input", () => aplicar(campo));
  }

  // Cada campo de CEP preenche o endereço que está no mesmo bloco.
  for (const cep of document.querySelectorAll("[data-mascara=cep]")) {
    const bloco = cep.closest("[data-endereco]") || cep.form;
    const campo = (nome) => bloco.querySelector(`[data-campo=${nome}]`);
    const estado = bloco.querySelector("[data-estado-cep]");
    let ultimo = cep.value.replace(/\D/g, "");

    cep.addEventListener("input", async () => {
      const numero = cep.value.replace(/\D/g, "");
      if (numero.length !== 8 || numero === ultimo) return;
      ultimo = numero;
      estado.textContent = window.tr("Buscando o endereço…");
      let resposta = null;
      try {
        resposta = await fetch(`/cep/${numero}`);
      } catch { /* sem rede: segue para o preenchimento manual */ }
      if (numero !== cep.value.replace(/\D/g, "")) return; // o CEP mudou enquanto buscava
      if (resposta?.ok) {
        const endereco = await resposta.json();
        for (const [nome, valor] of Object.entries(endereco)) campo(nome).value = valor.toUpperCase();
        estado.textContent = window.tr("Endereço preenchido. Confira e informe o número.");
        campo(endereco.logradouro ? "numero" : "logradouro").focus();
      } else {
        estado.textContent = window.tr(resposta?.status === 404
          ? "CEP não encontrado." : "Não foi possível buscar o CEP. Preencha o endereço.");
      }
    });
  }
})();
