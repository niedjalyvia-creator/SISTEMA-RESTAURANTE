"""
Módulo responsável pela conexão centralizada com o MongoDB Atlas.
"""
import os
from pymongo import MongoClient


class ConexaoMongo:
    """
    Encapsula a conexão com o banco de dados MongoDB Atlas.
    """
    _cliente = None
    _banco = None

    @classmethod
    def obter_banco(cls):
        """
        Retorna a instância do banco de dados 'sabor_campus_db'.
        """
        if cls._cliente is None:
            uri = os.getenv(
                "MONGO_URI",
                "mongodb+srv://niedjalyvia_db_user:auWGWAQf38Hx9VQ@bd2.hdqka3d.mongodb.net/",
            )
            cls._cliente = MongoClient(uri, serverSelectionTimeoutMS=5000)
            cls._banco = cls._cliente["sabor_campus_db"]
        return cls._banco
