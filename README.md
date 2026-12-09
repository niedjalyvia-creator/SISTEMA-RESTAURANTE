# SISTEMA-RESTAURANTE
# 🍽️ SaborCampus — Sistema de Gestão de Refeições Universitárias

Sistema web desenvolvido em **Python (Flask)** com **MongoDB** e arquitetura orientada a objetos para gerenciar a distribuição diária de refeições em um Restaurante Universitário (RU), contemplando estudantes bolsistas, não bolsistas, lista de espera e curadoria da nutricionista.

---

## 🎯 Funcionalidades Principais

### 👨‍🎓 Portal do Estudante
* **Confirmação de Presença (Bolsistas):** Estudantes com auxílio alimentação confirmam sua refeição dentro da janela de horário estipulada, garantindo a reserva da ficha.
* **Solicitação de Vaga / Lista de Espera (Não Bolsistas):** Estudantes sem bolsa podem solicitar fichas remanescentes ou ingressar automaticamente na lista de espera.
* **Regras de Horário:** Validação automática de horários limites para confirmação, cancelamento e liberação de vagas não utilizadas.

### 🥗 Painel da Nutricionista (Administração)
* **Gestão de Vagas Extras:** Definição da quantidade de refeições extras preparadas no dia, somadas às vagas liberadas por bolsistas que não confirmaram presença.
* **Curadoria da Lista de Espera:** Autonomia para promover estudantes da lista de espera para vagas disponíveis ou realizar substituições de forma controlada.
* **Auditoria em Tempo Real:** Registro detalhado de todas as operações e eventos executados pelas classes de domínio diretamente no MongoDB.

---

## 🏗️ Arquitetura do Projeto

O sistema segue a separação de responsabilidades entre camada de apresentação, domínio (POO) e persistência de dados:

```text
SISTEMA-RESTAURANTE/
├── app.py                 # Rotas Flask, controle de fluxo e renderização de templates
├── domain/                # Regras de negócio e entidades em Programação Orientada a Objetos
├── database/              # Conexão e repositórios de persistência com MongoDB
├── templates/             # Páginas HTML com Jinja2 (estudante.html, nutricionista.html, base/principal)
├── static/                # Arquivos estáticos (CSS, scripts e imagens)
├── requirements.txt       # Dependências Python do projeto
└── README.md              # Documentação do sistema
