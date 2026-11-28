"""
Dicionário de dados da camada silver.
Os comentários são gravados nas colunas da tabela Delta (COMMENT) e são lidos pelo Genie
como contexto semântico — por isso estão escritos para o gestor, não para o programador.
"""

TABELA_SILVER = (
    "Uma linha por aluno por ano da Pesquisa Extensiva do Desenvolvimento Educacional (PEDE) "
    "da Associação Passos Mágicos, anos 2022 a 2025. Chave: id_aluno + ano. "
    "Indicadores em escala 0 a 10 (quanto maior, melhor). "
    "ATENÇÃO: a numeração das fases mudou em 2025; para comparar anos use etapa_ensino."
)

COLUNAS_SILVER = {
    "id_aluno": "Identificador do aluno, estável entre 2022 e 2025. Em 2025 os RAs foram renumerados na origem; "
                "o id foi religado ao RA de 2024 (ver metodo_ligacao). Alunos sem par em 2024 recebem 'RA25-n'.",
    "ano": "Ano da avaliação PEDE (2022, 2023, 2024 ou 2025).",
    "ra_original": "RA exatamente como veio na planilha daquele ano (não usar para comparar anos).",
    "fase_original": "Valor original da coluna Fase (ex.: 'ALFA', 'FASE 3', '3B').",
    "fase_num": "Número da fase na Associação (ALFA = 0). Não comparável diretamente entre 2024 e 2025.",
    "turma": "Letra da turma.",
    "estrutura_fases": "'2022-2024 (antiga)' ou '2025 (nova)'. Em 2025 a Associação reestruturou as fases.",
    "etapa_ensino": "Agrupamento comparável entre anos: 0. Alfa, 1. Fund. anos iniciais, 2. Fund. anos finais, "
                    "3. Ensino Médio, 4. Universitário, 5. Formado.",
    "flag_casa_magica": "Verdadeiro para alunos da Casa Mágica (Fase 11 em 2025; turma 7E em 2024): "
                        "Ensino Médio técnico com bolsa, INDE calculado com fórmula própria.",
    "fase_ideal_texto": "Fase ideal para a idade do aluno (texto original).",
    "fase_ideal_num": "Número da fase ideal para a idade.",
    "defasagem": "Defasagem = fase efetiva - fase ideal. Negativo = atrasado; 0 = em fase; positivo = adiantado.",
    "nivel_defasagem": "Classificação do IAN: 'Em fase' (defasagem >= 0), 'Moderada' (-2 a -1), 'Severa' (< -2).",
    "genero": "Feminino ou Masculino.",
    "idade": "Idade do aluno no ano da avaliação.",
    "data_nascimento": "Data de nascimento (indisponível em 2022).",
    "ano_nascimento": "Ano de nascimento.",
    "ano_ingresso": "Ano em que o aluno entrou na Passos Mágicos.",
    "anos_no_programa": "Anos de permanência no programa = ano - ano_ingresso (0 = ingressante).",
    "instituicao_ensino": "Tipo de escola formal (texto original).",
    "tipo_instituicao": "Agrupamento: Pública, Privada (bolsa/parceria), Concluiu EM / Universitário, Outros.",
    "escola": "Nome da escola formal (disponível só em 2024 e 2025).",
    "inde": "INDE - Índice de Desenvolvimento Educacional (0-10). Média ponderada dos indicadores. "
            "Fases 0-10: IAN*0,1 + IDA*0,2 + IEG*0,2 + IAA*0,1 + IPS*0,1 + IPP*0,1 + IPV*0,2. "
            "Casa Mágica: IDA*0,5 + IEG*0,1 + IAA*0,1 + IPS*0,1 + ITP*0,1 + OE*0,1.",
    "pedra": "Classificação pelo INDE: Quartzo (< 6,2), Ágata (6,2-7,4), Ametista (7,4-8,5), Topázio (>= 8,5). "
             "Ordem crescente: Quartzo < Ágata < Ametista < Topázio.",
    "ian": "IAN - Indicador de Adequação de Nível (dimensão acadêmica). Valores possíveis: 10 (em fase), "
           "5 (defasagem moderada), 2,5 (defasagem severa).",
    "ida": "IDA - Indicador de Desempenho Acadêmico: média das notas de Matemática, Português e Inglês "
           "nas provas internas (Casa Mágica: média do boletim).",
    "ieg": "IEG - Indicador de Engajamento: entrega de lições de casa, atividades e voluntariado.",
    "iaa": "IAA - Indicador de Autoavaliação: questionário respondido pelo próprio aluno.",
    "ips": "IPS - Indicador Psicossocial: avaliação das psicólogas (comportamental, emocional, social).",
    "ipp": "IPP - Indicador Psicopedagógico: avaliação de educadores/psicopedagogos. Não existe em 2022.",
    "ipv": "IPV - Indicador do Ponto de Virada: avaliação de que o aluno está pronto para transformar sua vida "
           "pela educação. É o indicador de maior peso junto com IDA e IEG.",
    "itp": "ITP - Indicador Interpessoal e Intrapessoal. Só Casa Mágica 2025 (substitui o IPP).",
    "oe": "OE - Indicador de Orientação de Estudos. Só Casa Mágica 2025 (substitui o IPV).",
    "nota_mat": "Nota de Matemática.",
    "nota_por": "Nota de Português.",
    "nota_ing": "Nota de Inglês (não aplicada em todas as fases).",
    "n_avaliadores": "Número de avaliadores do aluno no conselho.",
    "atingiu_pv": "Atingiu o Ponto de Virada (só 2022).",
    "indicado_pv": "Indicado ao Ponto de Virada (só 2022).",
    "rec_psicologia": "Recomendação da psicologia (só 2022).",
    "rec_avaliador_1": "Recomendação do avaliador 1 (só 2022), ex.: 'Promovido de Fase'.",
    "inde_recalculado": "INDE recalculado com os pesos oficiais, para controle de qualidade (nulo em 2022).",
    "dif_inde_recalculado": "Diferença absoluta entre INDE informado e recalculado.",
    "flag_inde_divergente": "Verdadeiro se a diferença for maior que 0,05.",
    "flag_universitario_ou_formado": "Verdadeiro para universitários e formados (normalmente sem indicadores).",
    "flag_indicadores_completos": "Verdadeiro se o aluno tem todos os indicadores principais preenchidos.",
    "_linha_origem": "Linha na aba original do Excel (rastreabilidade).",
    "metodo_ligacao": "Como o id_aluno foi obtido: ra_original (2022-2024), data_nasc+genero ou "
                      "inde24+genero+ingresso (2025 ligado a 2024), sem_par_2024 (2025 sem histórico).",
    "primeiro_ano_base": "Primeiro ano em que o aluno aparece na base.",
    "qtd_anos_base": "Quantos anos (1 a 4) o aluno aparece na base.",
    "ano_anterior": "Ano anterior em que o aluno aparece.",
    "delta_inde": "Variação do INDE em relação ao ano imediatamente anterior (nulo se não houver).",
    "delta_ida": "Variação do IDA em relação ao ano anterior.",
    "delta_ieg": "Variação do IEG em relação ao ano anterior.",
    "delta_ian": "Variação do IAN em relação ao ano anterior.",
    "delta_ipv": "Variação do IPV em relação ao ano anterior.",
    "delta_ips": "Variação do IPS em relação ao ano anterior.",
    "delta_iaa": "Variação do IAA em relação ao ano anterior.",
    "delta_ipp": "Variação do IPP em relação ao ano anterior.",
    "pedra_anterior": "Pedra no ano anterior.",
    "mudanca_pedra": "Degraus de mudança de pedra vs. ano anterior (+1 = subiu uma pedra, -1 = desceu).",
    "presente_ano_seguinte": "Verdadeiro se o aluno aparece na base no ano seguinte (permanência). "
                             "Nulo em 2025 (ainda não se sabe).",
}
