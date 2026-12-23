# Cited RAG: case study

**Problem.** A property manager with a housing-law question has to find the right provision and check it in the official text.

**Solution.** The tool searches three Polish housing acts. It shows up to three provisions with an excerpt and a link to the official PDF, or refuses when the evidence is weak. It runs locally after setup.

**Measured result.** For 29 of 32 held-out questions the right provision was in the first five results. It refused 5 of 8 questions it should refuse and wrongly refused 1 of 32 (`make eval`).

**What a measurement changed.** The first version refused only 1 of 8 such questions. Thresholds fitted on separate questions raised this to 5 of 8, at the cost of 1 wrong refusal in 32. A later study of three answers that reranking made worse found no setting that passed the rule set in advance, so nothing was changed ([study](rerank-study.md)).

**Limits.** On 30 separate everyday questions, it refused 11 that the acts do answer (`make route-funnel`). It accepted all 3 questions with a false premise. A model wrote the questions and labels; no lawyer checked them. Generated answers are not measured. Not legal advice.

**In one line for a CV:** Designed and evaluated a legal search tool with citations, built with AI coding agents: right provision in the top five for 29 of 32 held-out questions, with known failure cases documented.

## Po polsku

**Problem.** Zarządca nieruchomości z pytaniem prawnym musi znaleźć właściwy przepis i sprawdzić go w urzędowym tekście.

**Rozwiązanie.** Program przeszukuje trzy ustawy mieszkaniowe. Pokazuje do trzech przepisów z fragmentem i linkiem do urzędowego PDF albo odmawia, gdy podstawa jest słaba. Po instalacji działa lokalnie.

**Zmierzony wynik.** W 29 z 32 pytań testowych właściwy przepis był w pierwszej piątce wyników. Program odmówił w 5 z 8 pytań, w których powinien, i błędnie w 1 z 32 (`make eval`).

**Co zmienił pomiar.** Pierwsza wersja odmawiała tylko w 1 z 8 takich pytań. Progi dobrane na osobnych pytaniach dały 5 z 8, kosztem 1 błędnej odmowy na 32. Późniejsze badanie trzech odpowiedzi, które pogorszyło ponowne sortowanie, nie znalazło ustawienia spełniającego regułę zapisaną z góry, więc nic nie zmieniono.

**Ograniczenia.** Na 30 osobnych codziennych pytaniach program odmówił w 11, choć odpowiedź jest w ustawach (`make route-funnel`). Przyjął wszystkie 3 pytania z błędnym założeniem. Pytania i etykiety napisał model, nie sprawdził ich prawnik. Odpowiedzi generowane nie są zmierzone. To nie jest porada prawna.

**Jedno zdanie do CV:** Zaprojektowanie i ocena wyszukiwarki przepisów z cytatami, zbudowanej z agentami AI: właściwy przepis w pierwszej piątce w 29 z 32 pytań testowych, z opisanymi przypadkami błędów.
