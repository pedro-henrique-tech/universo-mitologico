# Relatório de validação - Universo Mitológico v3

## Verificações realizadas

- Compilação de todos os módulos Python: aprovada (`py_compile`).
- Teste headless de 100 anos, seed 7: 7.300 ticks em aproximadamente 9 segundos; 10 povos no relatório final; sete espécies representadas; nenhum erro de execução.
- Testes headless de 100 anos, seeds 1, 2 e 3: aproximadamente 9 a 10 segundos por seed; em todos os três testes, as sete espécies estavam representadas no encerramento; nenhum erro de execução.
- Teste headless de 200 anos, seed 7: 14.600 ticks em 20,2 segundos (1,38 ms/tick); 123 guerras iniciadas, 17 extinções, 16 revoltas, 50 personagens criados e 8 julgamentos concluídos. Seis espécies estavam representadas no encerramento. Nenhuma ascensão foi aprovada nessa semente.
- Teste isolado do Tribunal: confirmou os 25 deuses e a conclusão bem-sucedida das cinco provas com um candidato de atributos máximos.

## Limitações conhecidas

- Não foi possível validar visualmente a janela Pygame neste ambiente porque Pygame não está instalado. O código passou na compilação, mas a interface precisa de teste visual local.
- A execução de 300 anos excedeu o limite de tempo disponível nesta sessão. O teste de 200 anos foi concluído; a validação de 300 a 500 anos deve ser repetida em ambiente local ou em execução mais longa.
- O teste de 200 anos não produziu ascensão aprovada. Isso não significa falha do mecanismo: os candidatos foram julgados e rejeitados ou morreram. O teste unitário confirmou o caminho de aprovação. A frequência de ascensão deve continuar sendo calibrada em várias sementes.
- O equilíbrio é probabilístico. A meta é diversidade e possibilidade de recuperação, não imortalidade das espécies nem igualdade artificial entre elas.
