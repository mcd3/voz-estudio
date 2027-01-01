import argparse


def main():
    import uvicorn
    parser = argparse.ArgumentParser(description='Voz Estudio · aplicación local')
    parser.add_argument('--port', type=int, default=3010)
    parser.add_argument('--instance', default='')
    args = parser.parse_args()
    import os
    os.environ['VOZ_INSTANCE'] = args.instance
    host = os.environ.get('VOZ_HOST', '127.0.0.1')
    print(f'Voz Estudio: http://{host}:{args.port}', flush=True)
    uvicorn.run('voz_estudio.app:app', host=host, port=args.port)


if __name__ == '__main__':
    main()
