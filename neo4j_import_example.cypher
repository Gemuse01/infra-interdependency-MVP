
// Example Cypher import skeleton for later migration to Neo4j
LOAD CSV WITH HEADERS FROM 'file:///statements.csv' AS row
MERGE (s:GuidelineStatement {statement_id: row.statement_id})
SET s.raw_text = row.raw_text, s.clause_id = row.clause_id, s.document_name = row.document_name
MERGE (a:Actor {name: row.actor})
MERGE (i:Infrastructure {name: row.infrastructure})
MERGE (s)-[:MENTIONS_ACTOR]->(a)
MERGE (s)-[:MENTIONS_INFRA]->(i)
MERGE (a)-[r:GOVERNS]->(i)
ON CREATE SET r.weight = 1
ON MATCH SET r.weight = coalesce(r.weight, 0) + 1;
