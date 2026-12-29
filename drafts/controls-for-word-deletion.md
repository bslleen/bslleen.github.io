# Draft (not published): a control for word-deletion experiments

*Status: draft for Lina to rewrite in their own words. The build ignores this folder.*

Deleting a word from a sentence and watching a classifier change its answer does not
show that the model relied on that word. Deleting *any* word damages a short text.

A control separates the two effects. For each sentence:

1. delete the words under study and record whether the prediction changes;
2. delete the same number of other words, of similar length, several times with fixed seeds;
3. compare the first rate with the average of the second, with an interval from a
   paired bootstrap over sentences.

Things to decide before running anything: which cases are too ambiguous to edit,
what to do with sentences too short to have a control, and the single comparison
that counts. Write these down first.

What this does not show: that the edited sentences are natural, or that the result
holds for other models or other kinds of text.
