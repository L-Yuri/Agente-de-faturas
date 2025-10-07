import os
import json
from typing import List, Dict, Any
from dotenv import load_dotenv

## Importações AGNO
from agno.agent import Agent
from agno.tools import tool
from agno.models.google import Gemini

## Carrega as variaveis de ambiente do arquivo .env
load_dotenv()

## Tentar carregar a chave de API do Gemini
API_KEY = os.getenv("GEMINI_API_KEY")

## Dados Simulados (Transcrição bruta da CPFL)
## Texto que o AGNO/Gemini vai receber da ferramenta para fazer o parsing.
RAW_CHAT_TRANSCRIPT = {
    # Usando uma chave composta (CNPJ/CPF_ID_CONTA) para simular o ID unido da consulta
    "50109890000142_987654": """
    24/02/2025 10:44 - CPFL Energia: Olá, eu sou o analista virtual da CPFL. 
    24/02/2025 10:44 - CPFL Energia: Identifiquei que você possui débitos em aberto.
    24/02/2025 10:44 - Yuri: Sim
    24/02/2025 10:44 - CPFL Energia: Encontrei as contas abaixo 👇
    24/02/2025 10:45 - Yuri: Todas as Contas
    24/02/2025 10:45 - CPFL Energia: 1 - Mês referência: 02/2025:
     00020126980014br.gov.bcb.pix0136fbd3d4c6-160e-4c40-aa3f-f3e59cd38bee0236Conta Ref FEV/25 Vencimento 13/03/25520400005303986540815320.785802BR5913CPFL PAULISTA...
    24/02/2025 10:45 - CPFL Energia: Deseja visualizar código de barras?
    24/02/2025 10:45 - Yuri: Sim
    24/02/2025 10:45 - CPFL Energia: 1 - Mês referência: 02/2025:
     836800001536 207800403298 834830209039 101399754510
    
    --- Outra Conta Encontrada no Log ---
    
    01/10/2025 09:38 - CPFL Energia: Identifiquei que você possui uma conta referente ao mês 09/2025, no valor de R$1,96 com vencimento em 2025-10-28.
    01/10/2025 09:38 - CPFL Energia: Deseja acessar o código pix?
    01/10/2025 09:38 - Yuri: Sim
    """
}

# Definição das ferramentas tools do AGNO


@tool
def search_bill(id_usuario: str) -> str:
    """
    Função que simula a interação com o chatbot via WhatsApp. 
    Busca o log de transcrição bruta da conversa para o ID do cliente.
    """
    print(f"    [TOOL CHAT] Iniciando chat e interagindo para o ID: {id_usuario[:14]}...")
    
    # Simulação: Pega o log de chat pré-definido.
    if id_usuario in RAW_CHAT_TRANSCRIPT:
      print(f"    [TOOL CHAT] Fim da interação. Devolvendo transcrição do chat (texto bruto) para o Gemini.")
      return RAW_CHAT_TRANSCRIPT[id_usuario]
    else:
        return "Nenhuma conversa de fatura encontrada para este ID. O chat foi inconclusivo."  


# Bloco 3: Configuração do agente e execução

# Esquema JSON: Define a estrutura de saida que o Gemini deve seguir (obrigatorio para o parsing)
BILL_SCHEMA = {
    "type": "array",
    "description": "Lista de todas as faturas em aberto encontradas no chat bruto.",
    "items": {
        "type": "object",
        "properties": {
            "service_name": {"type": "string", "description": "Nome da concessionária (ex: CPFL Energia)."},
            "reference_month": {"type": "string", "description": "Mês de referência no formato MM/AAAA (ex: 02/2025)."},
            "due_date": {"type": "string", "description": "Data de vencimento no formato AAAA-MM-DD (ex: 2025-03-13)."},
            "amount": {"type": "number", "description": "Valor total da fatura (em formato numérico, ex: 15320.78)."},
            "status": {"type": "string", "description": "Status da conta (Aberto, Atrasado, Vencendo Hoje, etc.)."},
            "line_code": {"type": "string", "description": "Linha Digitável / Código de Barras."},
            "pix_code": {"type": "string", "description": "Código PIX Copia e Cola (se disponível, caso contrário, vazio)."},
        },
        "required": ["service_name", "reference_month", "due_date", "amount", "status", "line_code"],
    }
 }


def main():
    """
    Função principal que configura e execua o agente de IA.
    """
    if not API_KEY:
        print("ERRO: A variavel de ambiente GEMINI_API_KEY não foi configurada no arquivo .env.")
        return
    
    # MODELO: Configura o Gemini comoo cerebro
    try:
        # Usando modelo pro para maior estabilidade no JSON
        gemini_model = Gemini(
            id="gemini-2.5-pro",
            api_key=API_KEY
        )
    except Exception as e:
        print(f"\n!!! Erro: FALHA AO INICIAR MODELO. DETALHE {e}")
        return

   
    # AGENTE; Configura o Agente AGNO
    try:
        bill_assistant_agent = Agent(
            # Intrução detalhada para o Gemini sobre o que deve fazer
            description="Você é um assistente financeiro especializado em buscar e analisar faturas de concessionárias a partir de logs de chat. Sua única tarefa é usar o WhatsAppBillTool para obter a transcrição bruta do chat e, em seguida, PARSEAR rigorosamente o texto, extraindo todos os valores de contas em aberto e formatando-os EXCLUSIVAMENTE no esquema JSON fornecido. NÂO gere nenhum texto de conversa.",
            model=gemini_model,
            tools=[search_bill], # O agente sabe que pode usar essa ferramenta
            output_schema=BILL_SCHEMA, # Força o AGENTE a retornar o JSON
            #verbose=True ###REMOVIDO PARA CORRIGIR O TYPEERROR
        )
    except Exception as e:
        print(f"\n!!! ERRO: FALHA AO CRIAR AGENTE. DETALHE: {e}")
        return

    # EXECUÇÂO: A "pergunta" que dispara o Agente
    user_query = "Por favor, Busque e analise as contas em aberto para o ID '50109890000142_987654' e me retorne uma lista estruturada."

    print("-" * 50)
    print(f"-> EXECUTANDO AGENTE COM A TAREFA: {user_query}")
    print("-" * 50)

    # Adiciona diagnostico de chave para verificação
    print(f"[DIAGNÓSTICO] Chave Gemini: {API_KEY[:4]}...{API_KEY[-4:]}")

    # Adiciona um bloco try/except anbrangente para capturar erros de PI/tempo Limite
    try:
        # Roda o Agente e captura a resposta JSON (como str)
        response_json_string = bill_assistant_agent.run(user_query)

        # RESULTADO: Apresentação da saída JSON
        print("\n[RESULTADO FINAL DO AGENTE (JSON ESTRUTURADO)]")

        # Tentativa de formatar e imprimir o JSON para melhor visualização
        try:
            # Converter a string JSON bruta em um objeto Python
            parsed_json = json.loads(response_json_string)
            # Imprime o objeto Python de forma formatada e legivel
            print(json.dumps(parsed_json, indent=4, ensure_ascii=False))
        except json.JSONDecodeError:
            print("\n--- ERRO NA DECODIFICAÇÃO JSON ---")
            print("Resposta Bruta do Gemini (não conseguiu gerar um JSON valido:\n)", response_json_string)
        except Exception as e:
            print(f"Erro Inesperado ao processar o resultado: {e}")

    except Exception as api_e:
        print("\n!!! ERRO CRÍTICO NA COMUNICAÇÃO COM A API DO GEMINI !!!")
        print(f"O AGNO não conseguiu completar a chamada. Possíveis causas:")
        print(f"1. CHAVE API Inválida (Verifique o arquivo .env).")
        print(f"2. Erro de Quota (limite de uso atingido).")
        print(f"3. Falha na conexão de rede/tempo limite.")
        print(f"Detalhes do erro: {api_e}")

    print("\n" + "-" * 50)
    

# Inicia a função principal do Script
if __name__ == "__main__":
    main()