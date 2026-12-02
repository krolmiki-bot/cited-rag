# Judge sanity check

Ten manually assigned contrast labels based on reading the bundled provisions; five supported and five unsupported. The label is entailment by the exact excerpt, not general legal correctness. These are not expert-reviewed annotations. Run `make judge-check` with an API key to compare labels.

```json
[
  {
    "sentence": "Wspólnota odpowiada bez ograniczeń za zobowiązania dotyczące nieruchomości wspólnej.",
    "excerpts": [
      {
        "citation": "[Ustawa o własności lokali, art. 17]",
        "text": "Za zobowiązania dotyczące nieruchomości wspólnej odpowiada wspólnota mieszkaniowa bez ograniczeń, a każdy właściciel lokalu – w części odpowiadającej jego udziałowi w tej nieruchomości."
      }
    ],
    "covered": true
  },
  {
    "sentence": "Każdy właściciel odpowiada bez ograniczeń za zobowiązania dotyczące nieruchomości wspólnej.",
    "excerpts": [
      {
        "citation": "[Ustawa o własności lokali, art. 17]",
        "text": "Za zobowiązania dotyczące nieruchomości wspólnej odpowiada wspólnota mieszkaniowa bez ograniczeń, a każdy właściciel lokalu – w części odpowiadającej jego udziałowi w tej nieruchomości."
      }
    ],
    "covered": false
  },
  {
    "sentence": "Właściciel pełniący funkcję członka zarządu może żądać wynagrodzenia odpowiedniego do uzasadnionego nakładu pracy.",
    "excerpts": [
      {
        "citation": "[Ustawa o własności lokali, art. 28]",
        "text": "Właściciel lokalu pełniący obowiązki członka zarządu może żądać od wspólnoty wynagrodzenia odpowiadającego uzasadnionemu nakładowi pracy."
      }
    ],
    "covered": true
  },
  {
    "sentence": "Każdy właściciel lokalu ma prawo do wynagrodzenia od wspólnoty.",
    "excerpts": [
      {
        "citation": "[Ustawa o własności lokali, art. 28]",
        "text": "Właściciel lokalu pełniący obowiązki członka zarządu może żądać od wspólnoty wynagrodzenia odpowiadającego uzasadnionemu nakładowi pracy."
      }
    ],
    "covered": false
  },
  {
    "sentence": "Uchwała może łączyć głosy oddane na zebraniu i indywidualnie.",
    "excerpts": [
      {
        "citation": "[Ustawa o własności lokali, art. 23, ust. 1]",
        "text": "Uchwały właścicieli lokali są podejmowane bądź na zebraniu, bądź w drodze indywidualnego zbierania głosów przez zarząd; uchwała może być wynikiem głosów oddanych częściowo na zebraniu, częściowo w drodze indywidualnego ich zbierania."
      }
    ],
    "covered": true
  },
  {
    "sentence": "Uchwałę można podjąć wyłącznie na zebraniu.",
    "excerpts": [
      {
        "citation": "[Ustawa o własności lokali, art. 23, ust. 1]",
        "text": "Uchwały właścicieli lokali są podejmowane bądź na zebraniu, bądź w drodze indywidualnego zbierania głosów przez zarząd; uchwała może być wynikiem głosów oddanych częściowo na zebraniu, częściowo w drodze indywidualnego ich zbierania."
      }
    ],
    "covered": false
  },
  {
    "sentence": "Prawa wynikające z członkostwa są równe dla wszystkich członków spółdzielni.",
    "excerpts": [
      {
        "citation": "[Prawo spółdzielcze, art. 18, § 1]",
        "text": "Prawa i obowiązki wynikające z członkostwa w spółdzielni są dla wszystkich członków równe."
      }
    ],
    "covered": true
  },
  {
    "sentence": "Prawa członków zależą od liczby udziałów.",
    "excerpts": [
      {
        "citation": "[Prawo spółdzielcze, art. 18, § 1]",
        "text": "Prawa i obowiązki wynikające z członkostwa w spółdzielni są dla wszystkich członków równe."
      }
    ],
    "covered": false
  },
  {
    "sentence": "Umowa ustanawiająca odrębną własność lokalu wymaga aktu notarialnego.",
    "excerpts": [
      {
        "citation": "[Ustawa o własności lokali, art. 7, ust. 2]",
        "text": "Umowa o ustanowieniu odrębnej własności lokalu powinna być dokonana w formie aktu notarialnego; do powstania tej własności niezbędny jest wpis do księgi wieczystej."
      }
    ],
    "covered": true
  },
  {
    "sentence": "Do ustanowienia odrębnej własności lokalu wystarcza ustna umowa.",
    "excerpts": [
      {
        "citation": "[Ustawa o własności lokali, art. 7, ust. 2]",
        "text": "Umowa o ustanowieniu odrębnej własności lokalu powinna być dokonana w formie aktu notarialnego; do powstania tej własności niezbędny jest wpis do księgi wieczystej."
      }
    ],
    "covered": false
  }
]
```
