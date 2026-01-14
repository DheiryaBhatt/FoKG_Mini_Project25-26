## Overview

The Knowledge Graph Fact Checker reads RDF files containing reified statements, extracts triples (subject-predicate-object), queries them against DBpedia's SPARQL endpoint, and outputs truth values in GERBIL format.

## Project Structure

```
FoKG/
├── run.py                  # Main application with OOP architecture
├── requirements.txt        # Python dependencies
├── README.md              # This file
├── KG-2022-train.nt       # Training dataset
├── KG-2022-test.nt        # Test dataset
├── configs/
│   └── config.ini         # Configuration file
└── results/               # Output directory
    └── *.ttl              # Result files
```

## Required Libraries for Running run.py file

- Python 3.7+
- rdflib
- SPARQLWrapper

## Installation


1. Install required dependencies:
```bash
pip install -r requirements.txt
```

## run.py commands for running the code and seeing the results.

```bash
python run.py --input <input_file> --output <output_file>
```

### Command-Line Arguments

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--input` | Yes | - | Input RDF file (Turtle or N-Triples format) |
| `--output` | Yes | - | Output file path for results |
| `--batch-size` | No | 25 | Number of triples to process per SPARQL query |
| `--limit` | No | None | Limit the number of statements to process |

### Examples

**Process entire dataset:**
```bash
python run.py --input KG-2022-train.nt --output results/train_results.ttl
```

**Process with custom batch size:**
```bash
python run.py --input KG-2022-test.nt --output results/test_results.ttl --batch-size 50
```

**Process limited statements for testing:**
```bash
python run.py --input KG-2022-test.nt --output results/sample.ttl --limit 10
```

## Input Format

The input file should contain reified RDF statements in the following format:

```turtle
<statement_id> rdf:type rdf:Statement .
<statement_id> rdf:subject <subject_uri> .
<statement_id> rdf:predicate <predicate_uri> .
<statement_id> rdf:object <object_uri_or_literal> .
```

## Output Format

The output follows the GERBIL format with truth values:

```turtle
<statement_id> <http://swc2017.aksw.org/hasTruthValue> "1.0"^^<http://www.w3.org/2001/XMLSchema#double> .
<statement_id> <http://swc2017.aksw.org/hasTruthValue> "0.0"^^<http://www.w3.org/2001/XMLSchema#double> .
```

- **1.0** = Triple exists in DBpedia (verified as true)
- **0.0** = Triple does not exist in DBpedia (not verified)

