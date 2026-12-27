# RAG basics

RAG means retrieval augmented generation. The app first finds the useful parts of your documents, and then gives those parts to the model with the question.

A chunk is a small piece of a document. Chunks that are too large hide the useful sentence. Chunks that are too small lose their meaning.

An embedding is a list of numbers that represents the meaning of a text. Texts with a similar meaning have embeddings that are close together.

A citation shows which chunk supports an answer. The app must check every citation, because a model can name a source that does not exist.
