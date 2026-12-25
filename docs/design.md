# Siyaq (سياق): spelling mistakes that only the sentence shows

Status: 0.2.0. The first version was 0.1.0, 2026-12-24.

## Why

The Imla dictionary catches 1,237 of 1,582 real mistakes. Of the 345 it misses, 238 are one of three slips that give another real word: final ي and ى, the hamza of the alef, final ة and ه.

## Two checkers

1. The full checker reads the whole sentence. It is a small library written in Rust, in `engine`, for Linux on x86_64 with glibc 2.34 or newer. LibreOffice uses it.
2. The smaller checker, which was all of 0.1.0, looks at two words on each side. It is plain Python and JavaScript and needs nothing. LibreOffice falls back to it by itself wherever the library cannot be loaded, and web pages use it.

One file, `siyaq/sentences.gz`, holds what both learned.

## How the full checker decides

1. Every word is read with its confusable letters joined: أ إ آ as ا, ى as ي, ة as ه, ظ as ض. So the network never sees which one was typed.
2. A network of 7.4 million numbers, one byte each, reads the sentence and says which form of each such letter it expects. It learned from free text where most people spell well, see Sources.
3. Among the dictionary words with the same joined letters, the likeliest is compared with the typed one.
4. A small formula weighs that difference with what the smaller checker says, how common both words are, and how often people make that slip. It was fitted on 1,175 marks that were read and judged one by one, in `judged/fitting.tsv`. Of these, 106 are real mistakes from the people we worked with.
5. A mark is shown above one careful line, 2.33. It was fixed before the last test, and the last test was read after that.
6. أن and إن have their own rules, because grammar decides: after قال and its like it is إن, and إن is never changed after words of speech, at an opening or after a comma.

## Where it stays silent on purpose

1. بدا and بدأ, كره and كرة, لدي and لدى: the sentence rarely settles them.
2. إلي in a sentence shorter than 8 words, and علي or إلي beside a word about oneself. In 14 everyday sentences where the shadda shows that the word is personal, two would have been marked wrongly without this, both with إلي.
3. Sentences shorter than 7 words need more certainty. So «حصل علي جائزة» alone is not marked, though 0.1.0 marks it.
4. A first word that may be an order, such as اسمع.

## Results

`python3 measure.py` repeats the first two.

1. Real mistakes that the dictionary misses, in their sentences: 113 of 214 corrected, against 102 in 0.1.0. From the people we worked with 69 of 132, and from people kept aside 44 of 82. The formula never saw the second group. None corrected to another word.
2. New text, 154,820 words of Arabic Wikinews and Wikibooks that nothing had learned from. We read 100 of its marks: 93 right, 5 wrong, 2 unclear. And 45 marks on أن and إن: 42 right, 2 wrong, 1 unclear. All are in `judged/fresh.tsv`.
3. Three of the five wrong ones offered أنه after قال, where إنه is right. That was fixed after the reading, so the count above is from before the fix. Of the five, one is now offered rightly and two are no longer marked.
4. It marks about 1.8 words in 1,000 of that text, 0.7 of them on أن and إن.
5. Everyday sentences, 30,506 words from Tatoeba: 27 marks, against 51 from 0.1.0. We read 40 of those 51, and about half were wrong.
6. Mistakes put in by us, 300 of each kind: 87% of على and إلى written with ي, 78% of missing hamzas, 78% of أن and إن swapped, 64% of ة written as ه, 36% of final ي written as ى, 19% of ض and ظ, 13% of added hamzas and 9% of ه written as ة.

## What 0.1.0 said

The page of 0.1.0 said that 74 of 78 marks were right. The line had been chosen after seeing that sample. On new text we read 60 of its marks: 47 right, 10 wrong and 3 unclear, about 8 of 10.

## In LibreOffice

`office/checker.py` answers through the interface LibreOffice has for grammar checkers, so nothing else is installed.

1. The line is red, like the dictionary's, because the writer sees both as spelling.
2. It answers for the whole paragraph. If it answers for one sentence and the next character is a line break, LibreOffice does not ask again.
3. The library remembers the parts of a paragraph it has read. For a paragraph of 300 words the first check takes about 0.3 seconds, and each check while typing at its end about 0.02.
4. LibreOffice takes about 40 MB more memory than with the smaller checker.
5. LibreOffice needs its Python support. Some Linux systems put that in a package of its own.

Tried on clean systems: Debian 12 with LibreOffice 7.4, Debian 13 with 26.8, Ubuntu 22.04 with 7.3, Ubuntu 24.04 with 24.2, Fedora 44 with 26.2, and on Arch with 26.8.

## Teaching it again

The scripts are in `teach`. They need numpy, torch, hunspell, the built Imla folder beside this one, and the dumps. Reading and numbering give the same files every time. Training gives a slightly different network each time, because it stops by the clock. It needs a graphics card, and 45 minutes on an RTX 4050.

```sh
for n in 1 2 3 4; do python3 teach/read.py wikipedia arwiki-*-pages-articles$n.xml-*.bz2 $n; done
python3 teach/read.py wikisource arwikisource-*.xml.bz2 source
python3 teach/read.py wikiquote arwikiquote-*.xml.bz2 quote
python3 teach/read.py tatoeba ara_sentences.tsv.bz2 talk
python3 teach/prepare.py 1 2 3 4 source quote talk --aside 1 2 3 source quote
python3 teach/train.py 132:1,2,3,4 40:source 8:quote 12:talk --aside 1-aside,2-aside,3-aside source-aside,quote-aside
python3 teach/formula.py
python3 teach/store.py
engine/build.sh
```

`teach/costs.json` says how rare each slip is, counted from the real mistakes of the people we worked with.

## Left out

1. Agreement, such as هذه الكتاب. Our set of mistakes has none, so it cannot be measured.
2. A letter dropped or changed so that the word became another word.

## Sources

Text: Arabic Wikipedia, dump of 2026-12-01, Arabic Wikisource and Arabic Wikiquote, CC BY-SA 4.0, and Arabic sentences of Tatoeba, CC BY 2.0 France. Sentences and mistakes: LINDAT 11372/LRT-4763, CC BY-SA 4.0, as cleaned in Imla. The learned files and the files in `judged` are under CC BY-SA 4.0. The code is under MIT.
