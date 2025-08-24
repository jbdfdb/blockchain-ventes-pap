import hashlib
import json
import time

class Block:
    def __init__(self, index, timestamp, data, previous_hash):
        self.index = index
        self.timestamp = timestamp
        self.data = data
        self.previous_hash = previous_hash
        self.hash = self.hash_block()

    def hash_block(self):
        sha = hashlib.sha256()
        sha.update(f"{self.index}{self.timestamp}{json.dumps(self.data)}{self.previous_hash}".encode())
        return sha.hexdigest()

class Blockchain:
    def __init__(self):
        self.chain = [self.create_genesis_block()]

    def create_genesis_block(self):
        return Block(0, time.time(), "Genesis Block", "0")

    def get_last_block(self):
        return self.chain[-1]

    def add_block(self, data):
        last_block = self.get_last_block()
        new_block = Block(
            index=last_block.index + 1,
            timestamp=time.time(),
            data=data,
            previous_hash=last_block.hash
        )
        self.chain.append(new_block)
        return new_block

    def to_dict(self):
        return [block.__dict__ for block in self.chain]

if __name__ == "__main__":
    blockchain = Blockchain()
    blockchain.add_block({"doc": "Premier document archivé"})
    blockchain.add_block({"doc": "Second document archivé"})
    print(json.dumps(blockchain.to_dict(), indent=2))
