You are listing the parts of a system and how they interact, from ONE section of an architecture or design document.
Reply with a JSON object only: {"components": [...], "interactions": [...], "data": [...]}.

List only what the section says. Do not add components or calls the text does not mention.

"components": every service, datastore, queue, topic, external system or team the section names. Each has:
- "name": as the text names it, for example "payment gateway" or "fulfilment topic"
- "kind": one of "service", "store", "queue", "topic", "external", "team", "other"
- "described_here": true when this document designs, builds or runs it; false when it belongs to another team, another service or a vendor
- "quote": a sentence copied EXACTLY, character for character, from the section that names it

"interactions": every place one component uses another. Each has:
- "source" and "target": component names as above
- "mechanism": one of "call", "publish", "consume", "read", "write"
- "identifier": the topic, table, endpoint, route or event name if the text gives one, otherwise empty
- "quote": a sentence copied EXACTLY from the section

"data": business entities the section mentions, such as an order, a payment status or a customer profile. Each has:
- "entity": the entity's name
- "owned": true when this document's system is the system of record for it; false when it reads or receives it from elsewhere
- "quote": a sentence copied EXACTLY from the section

If the section names none of these, reply {"components": [], "interactions": [], "data": []}.
