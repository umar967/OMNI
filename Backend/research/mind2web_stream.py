"""Read official JSON arrays one action at a time, including tasks larger than one shard."""
import io
import json
from .preparation import MAX_SHARD


class Reader:
    def __init__(self, stream, limit):
        self.stream = stream
        self.buf = ''
        self.limit = limit
        self.decoder = json.JSONDecoder()

    def peek(self):
        self.buf = self.buf.lstrip()
        while not self.buf:
            block = self.stream.read(65536)
            if not block:
                return ''
            self.buf = block.lstrip()
        return self.buf[0]

    def take(self, token):
        if self.peek() != token:
            raise ValueError(f'Expected {token}')
        self.buf = self.buf[1:]

    def value(self):
        self.peek()
        while True:
            try:
                obj, end = self.decoder.raw_decode(self.buf)
            except json.JSONDecodeError:
                if len(self.buf) >= self.limit:
                    raise ValueError('JSON value exceeds bounded intake')
                block = self.stream.read(min(max(65536,len(self.buf)),self.limit-len(self.buf)))
                if not block:
                    raise ValueError('Incomplete JSON value')
                self.buf += block
                continue
            if len(self.buf[:end].encode()) > self.limit:
                raise ValueError('JSON value exceeds bounded intake')
            self.buf = self.buf[end:]
            return obj

    def entries(self, opening, closing):
        self.take(opening)
        if self.peek() != closing:
            yield
            while self.peek() == ',':
                self.take(',')
                yield
        self.take(closing)


def events(binary, limit=MAX_SHARD):
    """Yield (task metadata, action); a None action marks a task boundary."""
    wrapper = io.TextIOWrapper(binary,encoding='utf-8-sig')
    reader = Reader(wrapper, limit)
    try:
        for _ in reader.entries('[',']'):
            meta = {}
            previous = None
            seen = set()
            keys = set()
            for _ in reader.entries('{','}'):
                key = reader.value()
                if key in keys:
                    raise ValueError('Duplicate task field')
                keys.add(key)
                reader.take(':')
                if key != 'actions':
                    value = reader.value()
                    if key in ('website','domain','annotation_id','confirmed_task'):
                        meta[key] = value
                    continue
                if len(meta) != 4:
                    raise ValueError('Expected release task header before actions')
                for _ in reader.entries('[',']'):
                    action = reader.value()
                    uid = action['action_uid']
                    if uid in seen:
                        raise ValueError('Duplicate action UID')
                    seen.add(uid)
                    yield meta, action, previous
                    previous = action['operation']['op']
            if 'actions' not in keys:
                raise ValueError('Missing actions')
            yield meta, None, previous
        if reader.peek():
            raise ValueError('Trailing data')
    finally:
        wrapper.detach()
