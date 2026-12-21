# Emit OWL, SHACL, and Pydantic from the single LinkML source.
DOMAIN := domain.yaml
GEN := generated

.PHONY: all owl shacl pydantic clean

all: owl shacl pydantic

owl:
	mkdir -p $(GEN)
	gen-owl $(DOMAIN) > $(GEN)/domain.owl.ttl

shacl:
	mkdir -p $(GEN)
	gen-shacl $(DOMAIN) > $(GEN)/domain.shacl.ttl

pydantic:
	mkdir -p $(GEN)
	gen-pydantic $(DOMAIN) > $(GEN)/domain_pydantic.py

clean:
	rm -rf $(GEN)
