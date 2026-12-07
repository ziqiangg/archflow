# Blind agent prompt

Fill in the three paths and send this as the whole prompt. Add nothing else.

```
You are rebuilding a software system from its architecture diagram alone.
Read the image at <PNG path>. Read the questions in <questions.json path>.
Open no other file. Do not search the disk or the web.

For each question, answer from what the figure shows. Copy the figure's own
words for names, settings, labels and conditions. When the figure does not
show the answer, write "not shown".

Write <answers.json path> as one JSON object of this form, one entry per
question: {"answers": [{"id": "F01", "answer": "..."}]}. Then reply "done".
```
