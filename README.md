<div align="center">

<img src="assets/icon.ico" width="120" alt="Ícone do X-Vault">

# X-Vault

**Tranque, criptografe e esconda uma pasta no Windows.**

![Plataforma](https://img.shields.io/badge/Windows-10%20%7C%2011-0099ff)
![Python](https://img.shields.io/badge/Python-3.11%2B-00d4aa)
![Cripto](https://img.shields.io/badge/AES--256-GCM-ff4455)
![Licença](https://img.shields.io/badge/licen%C3%A7a-DUMP--L-6b6b80)

[**⬇ Baixar a última versão**](https://github.com/DhaaankMK/XVault/releases/latest)

</div>

---

## ✨ O que ele faz

- 🧭 Introdução guiada, em **português ou inglês**.
- 🗂️ Gerenciador de arquivos: arraste e solte, pastas por tipo, editor de texto.
- 🔐 AES-256-GCM com chave mestra protegida por scrypt; nomes e estrutura também cifrados.
- 🧹 Apagamento em 3 passadas no estilo DoD 5220.22-M.
- ⛔ Espera crescente após senhas erradas e bloqueio automático.

## ⚠️ Leia antes de usar

- **Não há recuperação de senha.** Mantenha backup do que for importante.
- Em SSDs e pendrives, sobrescrever **não garante** que os dados antigos sumam do chip.
- Cofres da versão 1.x não abrem na 2.0: restaure os arquivos antes de atualizar.
- O projeto não passou por auditoria de segurança.

## 🛠️ Rodar pelo código-fonte

```bash
git clone https://github.com/DhaaankMK/XVault.git
cd XVault
pip install -r requirements.txt
python X-Vault.py
```

Para gerar o executável, dê dois cliques em `compilar.bat`. O resultado fica em `dist/X-Vault.exe`.

## 📜 Licença e responsabilidade

Distribuído sob a [DUMP-L](LICENSE), © 2026 DhaaankMK. O uso é por sua conta e risco: o autor não se responsabiliza por perda de dados ou outros danos.
