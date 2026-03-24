from pymongo import MongoClient

_client = MongoClient("mongodb://localhost:27017")
_db = _client["marriage_bureau"]

def get_db():
    return _db
