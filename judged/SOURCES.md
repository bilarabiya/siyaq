# Sources

These files are under the Creative Commons Attribution ShareAlike 4.0 license, whose text is in `LICENSES/CC-BY-SA-4.0.txt`.

1. `sentences.tsv`: mistakes and their sentences from LINDAT, https://hdl.handle.net/11372/LRT-4763, CC BY-SA 4.0, as cleaned in Imla. Each mistake is put in brackets.
2. `marks.tsv`: short pieces of Arabic Wikipedia articles, https://ar.wikipedia.org, CC BY-SA 4.0, each with our judgment.
3. `outside.tsv`: short pieces of Arabic Wikinews, https://ar.wikinews.org, CC BY 2.5, and Arabic Wikibooks, https://ar.wikibooks.org, CC BY-SA 4.0, each with our judgment.

In the pieces, `<s>` is a sign, `<n>` a number, `<l>` a Latin word and `<?>` a word that the dictionary does not know.

`fitting.tsv` and `fresh.tsv` hold whole sentences with the word in brackets, what was offered, and our judgment.

1. `fitting.tsv`, column `source`: `news and books` is Arabic Wikinews and Arabic Wikibooks, `tatoeba` is https://tatoeba.org, CC BY 2.0 France, `mistakes` is `sentences.tsv`, and `earlier marks` is `marks.tsv` and `outside.tsv` with their signs written out.
2. `fresh.tsv`: Arabic Wikinews and Arabic Wikibooks, licensed as above. Not used for learning or fitting.
