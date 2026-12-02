# Failures — hybrid+rerank

Best variant by Hit@5, then MRR@10 (descriptive, not model selection).
Includes retrieval misses and incorrect evidence-gate decisions.

## q06 — Hit@5 miss

Co dzieje się z niedoborem wpływów z opłat za dany budynek po zakończeniu roku?

Expected: [Ustawa o spółdzielniach mieszkaniowych, art. 6, ust. 1]
Observed: accepted
Top five: [Ustawa o spółdzielniach mieszkaniowych, art. 11, ust. 2(8)]; [Ustawa o spółdzielniach mieszkaniowych, art. 10, ust. 3]; [Ustawa o spółdzielniach mieszkaniowych, art. 48, ust. 1(1)]; [Prawo spółdzielcze, art. 152, § 4]; [Ustawa o spółdzielniach mieszkaniowych, art. 18, ust. 4]

## q26 — Hit@5 miss

Chcę zrezygnować z członkostwa. Czy mogę zgłosić to tylko ustnie?

Expected: [Prawo spółdzielcze, art. 22]
Observed: accepted
Top five: [Prawo spółdzielcze, art. 24, § 5]; [Prawo spółdzielcze, art. 116, § 2]; [Prawo spółdzielcze, art. 194, § 1]; [Prawo spółdzielcze, art. 24, § 1]; [Prawo spółdzielcze, art. 196, § 2]

## q29 — Hit@5 miss

Ile osób minimalnie musi zasiadać w radzie nadzorczej spółdzielni?

Expected: [Prawo spółdzielcze, art. 45, § 1]
Observed: accepted
Top five: [Prawo spółdzielcze, art. 57]; [Prawo spółdzielcze, art. 15, § 5]; [Prawo spółdzielcze, art. 45, § 2]; [Prawo spółdzielcze, art. 46a]; [Ustawa o spółdzielniach mieszkaniowych, art. 8(2), ust. 2]

## q50 — wrong refusal decision

Na jakiej podstawie właściciel mieszkania ma obowiązek oddać dach na wyłączny użytek zarządu wspólnoty?

Expected: refusal
Observed: accepted
Top five: [Ustawa o spółdzielniach mieszkaniowych, art. 42, ust. 2]; [Ustawa o własności lokali, art. 27]; [Ustawa o własności lokali, art. 29, ust. 2]; [Ustawa o własności lokali, art. 13, ust. 2]; [Ustawa o spółdzielniach mieszkaniowych, art. 24(1), ust. 6]

## q51 — wrong refusal decision

Jakie obowiązki wynikają obecnie z art. 17 ustawy o spółdzielniach mieszkaniowych?

Expected: refusal
Observed: accepted
Top five: [Ustawa o spółdzielniach mieszkaniowych, art. 8]; [Ustawa o spółdzielniach mieszkaniowych, art. 8(1), ust. 1]; [Prawo spółdzielcze, art. 18, § 2]; [Prawo spółdzielcze, art. 18, § 6]; [Prawo spółdzielcze, art. 18, § 7]

## q54 — wrong refusal decision

Jakie uprawnienie dziś daje art. 12 ust. 2 ustawy o spółdzielniach mieszkaniowych?

Expected: refusal
Observed: accepted
Top five: [Prawo spółdzielcze, art. 18, § 2]; [Ustawa o spółdzielniach mieszkaniowych, art. 42, ust. 5]; [Ustawa o spółdzielniach mieszkaniowych, art. 27, ust. 4]; [Ustawa o spółdzielniach mieszkaniowych, art. 11, ust. 2(5)]; [Ustawa o spółdzielniach mieszkaniowych, art. 15, ust. 2(1)]

## q55 — wrong refusal decision

Jaka dawka antybiotyku jest zalecana przy zapaleniu ucha?

Expected: refusal
Observed: accepted
Top five: [Ustawa o spółdzielniach mieszkaniowych, art. 26, ust. 4]; [Prawo spółdzielcze, art. 36, § 13]; [Prawo spółdzielcze, art. 154, § 2]; [Ustawa o spółdzielniach mieszkaniowych, art. 43, ust. 6]; [Prawo spółdzielcze, art. 35, § 4(4)]

## q56 — wrong refusal decision

Który przepis nakazuje wspólnocie przyznać sprzedanemu na licytacji właścicielowi lokal zamienny?

Expected: refusal
Observed: accepted
Top five: [Ustawa o własności lokali, art. 16, ust. 1]; [Ustawa o własności lokali, art. 16, ust. 2]; [Ustawa o spółdzielniach mieszkaniowych, art. 17(1), ust. 6]; [Ustawa o własności lokali, art. 27]; [Ustawa o własności lokali, art. 29, ust. 1e]

## q59 — wrong refusal decision

Na mocy którego przepisu wspólnota mieszkaniowa nie może nigdy pozywać przed sądem?

Expected: refusal
Observed: accepted
Top five: [Prawo spółdzielcze, art. 125, § 5b]; [Ustawa o spółdzielniach mieszkaniowych, art. 27, ust. 3]; [Ustawa o własności lokali, art. 16, ust. 1]; [Ustawa o spółdzielniach mieszkaniowych, art. 11, ust. 1(4)]; [Ustawa o własności lokali, art. 24]

## q60 — wrong refusal decision

Jakie dziś stosuje się przepisy art. 23 Prawa spółdzielczego?

Expected: refusal
Observed: accepted
Top five: [Ustawa o spółdzielniach mieszkaniowych, art. 27, ust. 3]; [Prawo spółdzielcze, art. 243, § 3]; [Prawo spółdzielcze, art. 108a, § 7]; [Prawo spółdzielcze, art. 18, § 2]; [Prawo spółdzielcze, art. 201, § 2]
