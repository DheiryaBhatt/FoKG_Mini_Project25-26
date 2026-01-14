import argparse
import time
from rdflib import Graph, Namespace
from SPARQLWrapper import SPARQLWrapper, JSON, POST
from urllib.error import HTTPError
import sys


class KnowledgeGraphConfig:
    """Configuration settings for knowledge graph fact checking."""
    
    def __init__(self, batch_size=25, sparql_endpoint="https://dbpedia.org/sparql"):
        self.batch_size = batch_size
        self.sparql_endpoint = sparql_endpoint
        self.truth_predicate = "http://swc2017.aksw.org/hasTruthValue"
        self.xsd_double = "http://www.w3.org/2001/XMLSchema#double"
        self.max_retries = 10
        self.retry_delay = 5
        self.batch_delay = 0.1


class RDFTripleExtractor:
    """Handles extraction of reified RDF triples from graphs."""
    
    def __init__(self):
        self.rdf_ns = Namespace("http://www.w3.org/1999/02/22-rdf-syntax-ns#")
        self.triples_list = []
        self.statement_ids = []
        self.triple_to_statement = {}
        self.statement_scores = {}
    
    def load_graph(self, file_path):
        """Parse RDF file into graph structure."""
        graph = Graph()
        graph.parse(file_path, format="turtle")
        return graph
    
    def extract_from_graph(self, graph):
        """Extract reified statements from graph."""
        for statement in graph.subjects(self.rdf_ns.type, self.rdf_ns.Statement):
            subject = graph.value(statement, self.rdf_ns.subject)
            predicate = graph.value(statement, self.rdf_ns.predicate)
            obj = graph.value(statement, self.rdf_ns.object)
            
            if subject and predicate and obj:
                self._register_triple(statement, subject, predicate, obj)
        
        return self.get_extracted_data()
    
    def _register_triple(self, statement, subject, predicate, obj):
        """Register a single triple with its statement ID."""
        triple = (str(subject), str(predicate), str(obj))
        self.triples_list.append(triple)
        self.statement_ids.append(statement)
        
        triple_key = f"{subject} {predicate} {obj}"
        self.triple_to_statement[triple_key] = statement
        self.statement_scores[statement] = 0.0
    
    def get_extracted_data(self):
        """Return all extracted data."""
        return {
            'triples': self.triples_list,
            'statements': self.statement_ids,
            'mapping': self.triple_to_statement,
            'scores': self.statement_scores
        }


class SPARQLQueryBuilder:
    """Builds SPARQL queries for triple verification."""
    
    @staticmethod
    def create_batch_query(triple_batch):
        """Construct SPARQL VALUES query for batch."""
        query_parts = [
            "SELECT ?s ?p ?o WHERE {",
            "    VALUES (?s ?p ?o) {"
        ]
        
        for subj, pred, obj in triple_batch:
            query_parts.append(SPARQLQueryBuilder._format_triple_line(subj, pred, obj))
        
        query_parts.extend(["    }", "}"])
        return "\n".join(query_parts)
    
    @staticmethod
    def _format_triple_line(subj, pred, obj):
        """Format a single triple for VALUES clause."""
        if obj.startswith("http"):
            return f"        (<{subj}> <{pred}> <{obj}>)"
        else:
            sanitized_obj = obj.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')
            return f'        (<{subj}> <{pred}> "{sanitized_obj}")'


class SPARQLEndpointClient:
    """Manages communication with SPARQL endpoints."""
    
    def __init__(self, config):
        self.config = config
        self.wrapper = SPARQLWrapper(config.sparql_endpoint)
        self.wrapper.setReturnFormat(JSON)
        self.wrapper.setMethod(POST)
    
    def execute_query(self, query):
        """Execute query with automatic retry logic."""
        for attempt_number in range(1, self.config.max_retries + 1):
            print(f"Immediate Process Number : {attempt_number}")
            
            try:
                self.wrapper.setQuery(query)
                return self.wrapper.query().convert()
            except HTTPError as error:
                if error.code == 405 and attempt_number < self.config.max_retries:
                    time.sleep(attempt_number * self.config.retry_delay)
                else:
                    print(f"Query failed after {attempt_number} attempts: {error}")
                    return None
        
        return None


class FactVerificationEngine:
    """Core engine for verifying facts against knowledge graph."""
    
    def __init__(self, config, sparql_client):
        self.config = config
        self.sparql_client = sparql_client
        self.query_builder = SPARQLQueryBuilder()
        self.verified_triples = {}
    
    def verify_triples(self, triples, triple_mapping, score_dict):
        """Verify all triples in batches."""
        batch_size = self.config.batch_size
        total_batches = (len(triples) + batch_size - 1) // batch_size
        
        for batch_start in range(0, len(triples), batch_size):
            batch_end = batch_start + batch_size
            batch = triples[batch_start:batch_end]
            
            print(f"Evaluation of {total_batches} sequences : {batch_start}-{batch_end}")
            self._process_batch(batch, triple_mapping, score_dict)
            time.sleep(self.config.batch_delay)
        
        return self.verified_triples
    
    def _process_batch(self, batch, triple_mapping, score_dict):
        """Process a single batch of triples."""
        query = self.query_builder.create_batch_query(batch)
        response = self.sparql_client.execute_query(query)
        
        if response:
            self._parse_response(response, triple_mapping, score_dict)
    
    def _parse_response(self, response, triple_mapping, score_dict):
        """Parse SPARQL response and update scores."""
        print(response)
        
        if "results" in response and "bindings" in response["results"]:
            for binding in response["results"]["bindings"]:
                triple_key = self._extract_triple_key(binding)
                
                if triple_key in triple_mapping:
                    statement_id = triple_mapping[triple_key]
                    self.verified_triples[triple_key] = 1.0
                    score_dict[statement_id] = 1.0
    
    @staticmethod
    def _extract_triple_key(binding):
        """Extract triple key from SPARQL binding."""
        s_val = binding["s"]["value"]
        p_val = binding["p"]["value"]
        o_val = binding["o"]["value"]
        return f"{s_val} {p_val} {o_val}"


class ResultSerializer:
    """Serializes verification results to output format."""
    
    def __init__(self, config):
        self.config = config
    
    def write_results(self, score_dict, output_path):
        """Write results in GERBIL N-Triples format."""
        with open(output_path, "w", encoding="utf-8") as output_file:
            for statement_id, score in score_dict.items():
                line = self._format_result_line(statement_id, score)
                output_file.write(line)
    
    def _format_result_line(self, statement_id, score):
        """Format a single result line."""
        return f'<{statement_id}> <{self.config.truth_predicate}> "{score}"^^<{self.config.xsd_double}> .\n'


class FactCheckingPipeline:
    """Orchestrates the complete fact checking workflow."""
    
    def __init__(self, config):
        self.config = config
        self.extractor = RDFTripleExtractor()
        self.sparql_client = SPARQLEndpointClient(config)
        self.verification_engine = FactVerificationEngine(config, self.sparql_client)
        self.serializer = ResultSerializer(config)
    
    def execute(self, input_file, output_file, limit=None):
        """Execute the complete fact checking pipeline."""
        # Step 1: Load and extract triples
        graph = self.extractor.load_graph(input_file)
        data = self.extractor.extract_from_graph(graph)
        
        triples = data['triples']
        if limit:
            triples = triples[:limit]
            print(f"Processing {limit} Statements")
        
        # Step 2: Verify triples
        self.verification_engine.verify_triples(
            triples, 
            data['mapping'], 
            data['scores']
        )
        
        # Step 3: Write results
        self.serializer.write_results(data['scores'], output_file)
        print(f"Results written to {output_file}")


def main():
    parser = argparse.ArgumentParser(description="Knowledge Graph Fact Checker")
    parser.add_argument("--input", required=True, help="Input RDF file (TTL or NT format)")
    parser.add_argument("--output", required=True, help="Output file for results")
    parser.add_argument("--batch-size", type=int, default=25, help="Batch size for SPARQL queries")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of statements to process")
    args = parser.parse_args()
    
    # Initialize configuration and pipeline
    config = KnowledgeGraphConfig(batch_size=args.batch_size)
    pipeline = FactCheckingPipeline(config)
    
    # Execute fact checking
    pipeline.execute(args.input, args.output, args.limit)


if __name__ == "__main__":
    main()
