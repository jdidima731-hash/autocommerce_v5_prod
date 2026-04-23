"""
Minimal Redis TCP server using fakeredis for sandbox deployment.
Listens on port 6379 and handles basic Redis protocol commands.
"""
import asyncio
import fakeredis
import fakeredis.aioredis
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("redis-mock")

# Use fakeredis as the backend
fake_redis = fakeredis.FakeRedis()

async def handle_client(reader, writer):
    """Handle a Redis client connection using RESP protocol."""
    addr = writer.get_extra_info('peername')
    
    async def send_response(data):
        writer.write(data)
        await writer.drain()
    
    try:
        while True:
            # Read RESP protocol
            line = await reader.readline()
            if not line:
                break
            line = line.decode().strip()
            
            if line.startswith('*'):
                # Array command
                num_args = int(line[1:])
                args = []
                for _ in range(num_args):
                    bulk_line = await reader.readline()
                    bulk_line = bulk_line.decode().strip()
                    if bulk_line.startswith('$'):
                        length = int(bulk_line[1:])
                        data = await reader.read(length + 2)  # +2 for \r\n
                        args.append(data[:length].decode())
                
                if not args:
                    continue
                    
                cmd = args[0].upper()
                
                try:
                    if cmd == 'PING':
                        await send_response(b'+PONG\r\n')
                    elif cmd == 'SET':
                        if len(args) >= 3:
                            fake_redis.set(args[1], args[2])
                            await send_response(b'+OK\r\n')
                        else:
                            await send_response(b'-ERR wrong number of arguments\r\n')
                    elif cmd == 'GET':
                        val = fake_redis.get(args[1])
                        if val is None:
                            await send_response(b'$-1\r\n')
                        else:
                            val_bytes = val if isinstance(val, bytes) else val.encode()
                            await send_response(f'${len(val_bytes)}\r\n'.encode() + val_bytes + b'\r\n')
                    elif cmd == 'DEL':
                        count = fake_redis.delete(*args[1:])
                        await send_response(f':{count}\r\n'.encode())
                    elif cmd == 'EXISTS':
                        count = sum(1 for k in args[1:] if fake_redis.exists(k))
                        await send_response(f':{count}\r\n'.encode())
                    elif cmd == 'EXPIRE':
                        result = fake_redis.expire(args[1], int(args[2]))
                        await send_response(f':{1 if result else 0}\r\n'.encode())
                    elif cmd == 'TTL':
                        ttl = fake_redis.ttl(args[1])
                        await send_response(f':{ttl}\r\n'.encode())
                    elif cmd == 'INCR':
                        val = fake_redis.incr(args[1])
                        await send_response(f':{val}\r\n'.encode())
                    elif cmd == 'INCRBY':
                        val = fake_redis.incrby(args[1], int(args[2]))
                        await send_response(f':{val}\r\n'.encode())
                    elif cmd == 'SETEX':
                        fake_redis.setex(args[1], int(args[2]), args[3])
                        await send_response(b'+OK\r\n')
                    elif cmd == 'KEYS':
                        keys = fake_redis.keys(args[1] if len(args) > 1 else '*')
                        resp = f'*{len(keys)}\r\n'.encode()
                        for k in keys:
                            k_bytes = k if isinstance(k, bytes) else k.encode()
                            resp += f'${len(k_bytes)}\r\n'.encode() + k_bytes + b'\r\n'
                        await send_response(resp)
                    elif cmd == 'FLUSHALL' or cmd == 'FLUSHDB':
                        fake_redis.flushall()
                        await send_response(b'+OK\r\n')
                    elif cmd == 'INFO':
                        info = b'# Server\r\nredis_version:7.0.0\r\nredis_mode:standalone\r\n'
                        await send_response(f'${len(info)}\r\n'.encode() + info + b'\r\n')
                    elif cmd == 'SELECT':
                        await send_response(b'+OK\r\n')
                    elif cmd == 'AUTH':
                        await send_response(b'+OK\r\n')
                    elif cmd == 'QUIT':
                        await send_response(b'+OK\r\n')
                        break
                    elif cmd == 'COMMAND':
                        await send_response(b'*0\r\n')
                    elif cmd == 'CLIENT':
                        await send_response(b'+OK\r\n')
                    elif cmd == 'CONFIG':
                        await send_response(b'*0\r\n')
                    elif cmd == 'HSET':
                        # HSET key field value [field value ...]
                        if len(args) >= 4:
                            pairs = {}
                            for i in range(2, len(args), 2):
                                if i + 1 < len(args):
                                    pairs[args[i]] = args[i+1]
                            count = fake_redis.hset(args[1], mapping=pairs)
                            await send_response(f':{count}\r\n'.encode())
                        else:
                            await send_response(b':0\r\n')
                    elif cmd == 'HGET':
                        val = fake_redis.hget(args[1], args[2])
                        if val is None:
                            await send_response(b'$-1\r\n')
                        else:
                            val_bytes = val if isinstance(val, bytes) else val.encode()
                            await send_response(f'${len(val_bytes)}\r\n'.encode() + val_bytes + b'\r\n')
                    elif cmd == 'HGETALL':
                        data = fake_redis.hgetall(args[1])
                        resp = f'*{len(data)*2}\r\n'.encode()
                        for k, v in data.items():
                            k_b = k if isinstance(k, bytes) else k.encode()
                            v_b = v if isinstance(v, bytes) else v.encode()
                            resp += f'${len(k_b)}\r\n'.encode() + k_b + b'\r\n'
                            resp += f'${len(v_b)}\r\n'.encode() + v_b + b'\r\n'
                        await send_response(resp)
                    elif cmd == 'LPUSH':
                        count = fake_redis.lpush(args[1], *args[2:])
                        await send_response(f':{count}\r\n'.encode())
                    elif cmd == 'RPUSH':
                        count = fake_redis.rpush(args[1], *args[2:])
                        await send_response(f':{count}\r\n'.encode())
                    elif cmd == 'LRANGE':
                        items = fake_redis.lrange(args[1], int(args[2]), int(args[3]))
                        resp = f'*{len(items)}\r\n'.encode()
                        for item in items:
                            item_b = item if isinstance(item, bytes) else item.encode()
                            resp += f'${len(item_b)}\r\n'.encode() + item_b + b'\r\n'
                        await send_response(resp)
                    elif cmd == 'LLEN':
                        length = fake_redis.llen(args[1])
                        await send_response(f':{length}\r\n'.encode())
                    elif cmd == 'SADD':
                        count = fake_redis.sadd(args[1], *args[2:])
                        await send_response(f':{count}\r\n'.encode())
                    elif cmd == 'SMEMBERS':
                        members = fake_redis.smembers(args[1])
                        resp = f'*{len(members)}\r\n'.encode()
                        for m in members:
                            m_b = m if isinstance(m, bytes) else m.encode()
                            resp += f'${len(m_b)}\r\n'.encode() + m_b + b'\r\n'
                        await send_response(resp)
                    elif cmd == 'SISMEMBER':
                        result = fake_redis.sismember(args[1], args[2])
                        await send_response(f':{1 if result else 0}\r\n'.encode())
                    else:
                        # Unknown command - return OK to avoid breaking the app
                        logger.debug(f"Unknown command: {cmd} {args[1:]}")
                        await send_response(b'+OK\r\n')
                except Exception as e:
                    logger.error(f"Command error {cmd}: {e}")
                    await send_response(f'-ERR {str(e)}\r\n'.encode())
            
    except (asyncio.IncompleteReadError, ConnectionResetError):
        pass
    except Exception as e:
        logger.error(f"Client error: {e}")
    finally:
        writer.close()

async def main():
    server = await asyncio.start_server(handle_client, '0.0.0.0', 6379)
    logger.info("Mock Redis server running on port 6379")
    async with server:
        await server.serve_forever()

if __name__ == '__main__':
    asyncio.run(main())
