# Siyaq (سياق): spelling mistakes that only the sentence shows

Status: first version, 0.1.0, 2026-12-24.

## Why

The Imla dictionary catches 1,237 of 1,582 real mistakes. Of the 345 it misses, 238 are one of three slips that give another real word: final ي and ى, the hamza of the alef, final ة and ه.

## How it decides

1. For each word with such a rival, it counts how often each spelling appears beside the same neighbours, in 131 million words and signs of Arabic Wikipedia. Neighbours are compared without hamza and final dots, because they may be misspelled too.
2. `build.py` decides which spellings may be offered at all. A spelling that lives among the same neighbours as a commoner one is a variant or a mistake, such as إلي beside إلى, and is never offered in its place. Swaps that people rarely make, by our count of real mistakes, need more proof.
3. A mark needs a neighbour that supports the offer, and no neighbour that clearly supports the word as typed.
4. The clues are weighed by a small formula, fitted on 377 marks that were read and judged one by one.
5. Counts below 3 for one neighbour and 5 for two are dropped. This removes 94% of the entries and no accuracy.

## Results

1. Real mistakes that the dictionary misses, in their sentences: 102 of 214 corrected, 63 of 132 from the people we worked with and 39 of 82 from people kept aside. None corrected to another word. 137 mistakes could not be placed in their sentences and are not counted.
2. 100 marks from articles outside the training text, judged one by one at the line 0.7: 87 right. At the line 0.8, which we use, the version before the last change kept 78 of them, 74 right. The line was chosen after seeing this sample, so the next sample is the fairer test.
3. In those articles it marks about 0.9 words in 1,000. Most are real mistakes in the articles, so about one wrong mark in 15,000 to 20,000 words.
4. In 8,627 words of other documents: 13 marks after the last change, and one of them is clearly wrong. That change was made because of this text.
5. Writing of another kind: 60 marks from Arabic Wikinews, 53 right, and 60 from Wikibooks, 56 right. The wrong ones were mostly first person words, such as لدي and أدعي, and names. After we protected those, 6 of the 11 wrong marks remain and all 109 right ones. These judgments are in `judged/outside.tsv` and were not used to fit the weights.
6. The lighter file for web pages, 1.7 MB, corrects 104 of 214 and gives another word for 2.

## In LibreOffice

`office/checker.py` answers through the interface LibreOffice has for grammar checkers, so nothing else is installed. It loads what it learned at the first check, about 0.4 seconds, and then checks 8,600 words in 0.02 seconds. Tried in LibreOffice 26.8 on Linux: the line appears while typing, the suggestion replaces the word, and Ignore All silences that word only.

1. The line is red, like the dictionary's, because the writer sees both as spelling.
2. It answers for the whole paragraph. If it answers for one sentence and the next character is a line break, LibreOffice does not ask again.
3. LibreOffice needs its Python support. Some Linux systems put that in a package of its own.

## Left out

1. إن and أن: the neighbours do not decide.
2. Verbs right both ways, such as ألقى and ألقي, need much stronger proof.
3. Agreement, such as هذه الكتاب. Our set of mistakes has none, so it cannot be measured.

## Sources

Text: Arabic Wikipedia, dump of 2026-12-01, CC BY-SA 4.0. Sentences and mistakes: LINDAT 11372/LRT-4763, CC BY-SA 4.0, as cleaned in Imla. The learned file and the files in `judged` are under the same license. The code is under MIT.
