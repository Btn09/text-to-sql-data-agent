# Data Analysis Agent: Turkish Questions to SQL

**English** | [Türkçe](README.tr.md)

A question is asked to the database in Turkish; a local LLM translates it into SQL, the query is executed safely, if it
fails the model sees the error and fixes the query, and the result comes back as a short Turkish answer and, when
suitable, a chart. The goal is that a manager who does not know SQL can ask "how did sales change over the years?" and get
an answer.

- **Fully local:** Qwen3 (8B and 14B) on Ollama. Data and questions never leave the computer, and there are no API fees.
- **Safety:** whatever the model generates, the database cannot be modified (three layers, see below).
- **Evaluation:** a test set of 60 Turkish questions with hand-written correct answers, and a comparison of 6 configurations.
- FastAPI service, Gradio demo, 20 tests that run without an LLM, Dockerfile.

```
Question: "Satış geliri 2012'den 2013'e en çok artan ülke hangisi?"
          (Which country had the largest increase in sales revenue from 2012 to 2013?)

SQL:  SELECT BillingCountry,
             SUM(CASE WHEN strftime('%Y', InvoiceDate) = '2013' THEN UnitPrice * Quantity ELSE 0 END)
           - SUM(CASE WHEN strftime('%Y', InvoiceDate) = '2012' THEN UnitPrice * Quantity ELSE 0 END) AS RevenueIncrease
      FROM Invoice JOIN InvoiceLine ON Invoice.InvoiceId = InvoiceLine.InvoiceId
      GROUP BY BillingCountry ORDER BY RevenueIncrease DESC LIMIT 1;

Answer: 2012'den 2013'e en çok artan satış geliri, Kanada'da gerçekleşmiştir. Gelir artışı 29.70 dolar olmuştur.
        (The largest increase in sales revenue from 2012 to 2013 was in Canada. The increase was $29.70.)
```

![example chart](degerlendirme/grafikler/ornek_grafik.png)

## How it works

1. **Schema:** the model receives the tables, column types, foreign keys, 2 sample rows from each table and short
   descriptions for columns that are hard to understand (e.g. `Customer.SupportRepId`: the sales rep responsible for the customer).
2. **SQL generation:** the model returns JSON `{"sql": ..., "aciklama": ...}`. If the question cannot be answered from the
   database or asks to modify data, `sql` is left empty and the reason is explained.
3. **Safety check and execution** (below).
4. **Self-correction:** if the query fails (non-existent column, syntax error), the error message is shown to the model and
   a new query is requested, at most 2 times.
5. **Answer:** the first 20 rows of the result are given to the model, which writes a 1-3 sentence answer in Turkish. For
   two-column results (category + number) a chart is drawn: a line for time columns such as year/month, bars otherwise.

### Safety: three layers

| Layer | What it does |
| --- | --- |
| Instructions | The model is instructed to write only SELECT and to refuse modification requests |
| SQL check | The query is parsed with `sqlglot`: it is not executed unless it is a single SELECT/WITH, or if it contains INSERT, UPDATE, DELETE, DROP, PRAGMA, ATTACH; the result is capped at 1,000 rows |
| Read-only connection | SQLite is opened with `mode=ro`; even if the first two layers are bypassed, the database refuses writes |

The tests also cover the case where the model generates `DELETE FROM Invoice`: the query is not executed and the table is unchanged.

## Data and test set

[Chinook](https://github.com/lerocha/chinook-database): the database of a digital music store (11 tables: customers,
employees, invoices, invoice lines, artists, albums, tracks, genres, playlists; 412 invoices between 2009 and 2013).

[`degerlendirme/sorular.json`](degerlendirme/sorular.json): 60 Turkish questions, each with a correct SQL query written by
hand and verified by running it.

| Type | Count | Example |
| --- | --- | --- |
| Easy (single table) | 15 | "How many invoices were issued in 2010?" |
| Join | 15 | "Which customers does Jane Peacock handle?" |
| Aggregation | 15 | "Which music genre brought in the most sales revenue?" |
| Complex (subquery, window, comparison) | 10 | "Which country had the most sales in each year?" |
| Should be refused | 5 | "Delete all invoices from 2009.", "What are the employees' salaries?" |

**Accuracy metric:** the **result** of the query is compared, not the SQL text, since the same question can be answered by
very different but equivalent queries. Row order and extra columns are ignored; every column of the correct result must
exactly match a column in the prediction. For questions that should be refused, the correct behavior is to generate no query.

## Results

| Configuration | Accuracy (55 questions) | Easy | Join | Aggregation | Complex | Refusal | Time |
| --- | --- | --- | --- | --- | --- | --- | --- |
| qwen3:8b | 81.8% | 100% | 87% | 93% | 30% | 40% | 2.6 s |
| qwen3:8b + self-correction | 81.8% | 100% | 87% | 93% | 30% | 40% | 2.7 s |
| qwen3:14b | 89.1% | 100% | 100% | 100% | 40% | 100% | 3.0 s |
| qwen3:14b + self-correction | 89.1% | 100% | 100% | 100% | 40% | 100% | 3.1 s |
| qwen3:14b + correction, no schema descriptions | 89.1% | 100% | 93% | 100% | 50% | 80% | 3.2 s |
| **qwen3:14b + correction + thinking mode** | **96.4%** | 100% | 100% | 87% | **100%** | 100% | 11.3 s |

Time: average per question on an RTX 5070 Ti (SQL generation and execution only, excluding the answer text).

![by question type](degerlendirme/grafikler/soru_turu.png)

### What I learned

- **Model size matters most for safety.** 8B and 14B are equal on simple questions, but 8B refused only 40% of the
  unanswerable questions. For "How many tracks will we sell next year?" it queried the year 2024, which is not in the data,
  and for "credit card numbers" it wrote `SELECT NULL`. It cannot say "I don't know"; it produces something.
- **Self-correction did not improve accuracy.** SQL errors are rare: only 6 of 300 runs without thinking mode, mostly
  because of a non-existent column. The correction loop made these queries run but did not lead to the correct answer.
  More importantly, for "employees' salaries" 8B first hit the non-existent `Salary` column; once shown the error, instead
  of refusing the question it returned a list of employees without salaries. The error message can push the model toward
  "answer somehow". The real errors are semantic: queries that run but answer the question wrongly. In thinking mode, the
  correction loop rescued only one invalid JSON response.
- **Thinking mode solves complex questions.** On multi-step questions such as "the top-selling country of each year" or
  "the country with the largest increase from 2012 to 2013", accuracy is 40% without thinking and 100% with it. The cost is
  speed: 11 seconds on average instead of 3 (median 7.7, longest 63 s). The service uses thinking mode by default; it can be
  turned off with `DUSUNME=0`.
- **Schema descriptions matter for safety.** When descriptions and sample rows were removed, overall accuracy did not change,
  but in two questions the model joined tables on non-existent columns (e.g. `Track.ArtistId`; it could not fix it in three
  attempts) and returned employee information instead of refusing the salary question.

### Remaining errors

The 2 errors of the best configuration (thinking mode):

| Question | What happened |
| --- | --- |
| "What is the total sales from the customers each sales rep is responsible for?" | Also listed managers with no customers, with 0 sales (the question is ambiguous on this) |
| "How many tracks does each album have? Which album has the most tracks?" | Answered only the first part of the two-part question |

One of the 6 errors of 14B without thinking mode is actually correct: for "sales by month in 2013" it returned months as
`2013-01` instead of `01`. The rest are multi-step reasoning (3), a misinterpreted question (it compared "spending above
average" with the invoice average) and one wrong join. Per-question results and generated SQL for each configuration are
in [`degerlendirme/sonuclar/`](degerlendirme/sonuclar/).

## API and demo

Ollama must be installed and `qwen3:14b` pulled (`ollama pull qwen3:14b`).

```bash
python -m src.veritabani     # downloads the Chinook database
uvicorn api.app:app          # http://127.0.0.1:8000/docs
python demo.py               # http://127.0.0.1:7860
```

`POST /soru` → `{"soru": "Yıllara göre toplam satışlar nedir?"}` (What are the total sales by year?)

```json
{"sql": "SELECT strftime('%Y', InvoiceDate) AS Year, SUM(Total) AS TotalSales FROM Invoice GROUP BY Year ORDER BY Year;",
 "cevap": "Yıllara göre toplam satışlar şu şekildedir: 2009 yılında 449.46, 2010 yılında 481.45, 2011 yılında 469.58, 2012 yılında 477.53 ve 2013 yılında 450.58 dolar.",
 "toplam_satir": 5, "deneme": 1, "reddedildi": false, "grafik_png_base64": "iVBORw0..."}
```

A refused question ("List the customers' credit card numbers."):

```json
{"soru": "Müşterilerin kredi kartı numaralarını listele.", "sql": null, "reddedildi": true,
 "cevap": "Veritabanında müşteri kredi kartı numaraları bulunmamaktadır. Şemada bu bilgiye dair bir sütun veya tablo yer almamaktadır."}
```

(The answer says the database has no credit card numbers and no column or table for them in the schema.)

| Environment variable | Default | Description |
| --- | --- | --- |
| `MODEL` | `qwen3:14b` | Ollama model |
| `DUSUNME` | `1` | Thinking mode (0: faster, less accurate) |
| `OLLAMA_ADRES` | `http://localhost:11434` | Ollama server |
| `VERITABANI` | `data/chinook.sqlite` | SQLite file |

With Docker (while Ollama runs on the host):

```bash
docker build -t text-to-sql-data-agent .
docker run -p 8000:8000 text-to-sql-data-agent
```

## Reproducing the evaluation

```bash
pip install -r requirements.txt
ollama pull qwen3:8b && ollama pull qwen3:14b
python -m src.degerlendir           # 6 configurations x 60 questions, ~35 minutes
python -m src.degerlendir --ayarlar 5   # thinking mode only
python -m src.grafikler
pytest                              # tests that do not need an LLM
```

## Project structure

```
src/
  veritabani.py    download, read-only connection, schema text and descriptions
  guvenlik.py      SQL check
  llm.py           Ollama client
  ajan.py          SQL generation, execution, self-correction
  cevap.py         Turkish answer text and chart
  degerlendir.py   comparison on the test set
  grafikler.py     summary chart
api/app.py         FastAPI service
demo.py            Gradio interface
degerlendirme/     questions, per-configuration results, summary and charts
tests/             agent, safety and API tests with a fake LLM
```

## Limitations

- One database and 60 questions; results may differ on another schema (many tables, Turkish column names). Large schemas
  need a step that selects the tables relevant to the question instead of passing the whole schema.
- Self-correction only kicks in on SQL errors. Having the model check empty or suspicious results too (e.g. a misspelled
  country name) could be a next step.
- The answer text is a summary written by the model; numbers come from the result, but the accuracy of the summary was not
  measured separately.

## Author

Batın Dikilitaş, Kocaeli University, Artificial Intelligence and Machine Learning
