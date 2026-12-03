from qdrant_client import QdrantClient, models

COLLECTION_NAME = "permitrag_chunks"
from src.config import workspace_path

STORAGE_FOLDER = str(workspace_path("qdrant_data"))
VECTOR_SIZE = 1024  # the size bge-m3 produced in our smoke test


def open_store():
    # Local mode: Qdrant runs inside this Python process and saves to a folder.
    return QdrantClient(path=STORAGE_FOLDER)


def rebuild_collection(client):
    # Remove every old point, including old permissions. Keep the collection
    # open: qdrant-client 1.19.1 local delete_collection does not explicitly close
    # its SQLite handle before deleting its directory, which fails on Windows.
    if client.collection_exists(COLLECTION_NAME):
        vector_config = client.get_collection(COLLECTION_NAME).config.params.vectors
        if (not isinstance(vector_config, models.VectorParams) or
                vector_config.size != VECTOR_SIZE or vector_config.distance != models.Distance.COSINE):
            raise ValueError('Existing index has incompatible vector settings. Use a new workspace index.')
        client.delete(collection_name=COLLECTION_NAME,
                      points_selector=models.FilterSelector(filter=models.Filter()), wait=True)
        if client.count(collection_name=COLLECTION_NAME, exact=True).count != 0:
            raise RuntimeError('Old index points were not completely removed.')
        return

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=models.VectorParams(
            size=VECTOR_SIZE,
            distance=models.Distance.COSINE,
        ),
    )


def store_chunks(client, chunks, vectors):
    if len(chunks) != len(vectors):
        raise ValueError("chunk and vector counts differ")

    points = []
    for number, (chunk, vector) in enumerate(zip(chunks, vectors)):
        # Point IDs must be integers or UUIDs, so we use a counter.
        # The readable chunk_id (like "leave-policy#2") stays in the payload.
        points.append(models.PointStruct(id=number, vector=vector, payload=chunk))

    client.upsert(collection_name=COLLECTION_NAME, points=points)
