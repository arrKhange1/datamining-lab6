"""
Список роликов для анализа.
Короткие публичные ролики + локальные с озвучкой.
YouTube сейчас часто просит вход (бот-проверка), поэтому
основные источники — прямые mp4/webm и локальные файлы.
"""

VIDEOS = [
    {
        "id": "sintel_trailer",
        "url": "https://download.blender.org/durian/trailer/sintel_trailer-480p.mp4",
        "note": "мультфильм: люди, бой, дракон",
        "direct": True,
        "max_seconds": 55,
    },
    {
        "id": "bunny_trailer",
        "url": "https://media.w3.org/2010/05/bunny/trailer.mp4",
        "note": "мультфильм: кролик, животные, природа",
        "direct": True,
        "max_seconds": 60,
    },
    {
        "id": "movie_300",
        "url": "https://media.w3.org/2010/05/video/movie_300.mp4",
        "note": "короткий тестовый ролик w3c",
        "direct": True,
        "max_seconds": 60,
    },
    {
        "id": "tram_ride",
        "url": "https://upload.wikimedia.org/wikipedia/commons/transcoded/8/87/Schlossbergbahn.webm/Schlossbergbahn.webm.480p.vp9.webm",
        "note": "трамвай / город / люди",
        "direct": True,
        "max_seconds": 45,
        "ext": "webm",
    },
    {
        "id": "bbb_wiki",
        "url": "https://upload.wikimedia.org/wikipedia/commons/transcoded/c/c0/Big_Buck_Bunny_4K.webm/Big_Buck_Bunny_4K.webm.480p.vp9.webm",
        "note": "мультфильм big buck bunny: животные",
        "direct": True,
        "max_seconds": 60,
        "ext": "webm",
    },
    # локальные ролики с речью — для Whisper и тем (делает make_local_clips.py)
    {
        "id": "local_cooking",
        "url": None,
        "local_path": "data/videos/local_cooking.mp4",
        "note": "локальный: готовка пасты, речь про еду",
    },
    {
        "id": "local_cars",
        "url": None,
        "local_path": "data/videos/local_cars.mp4",
        "note": "локальный: дорога и машины, речь про транспорт",
    },
    {
        "id": "local_space",
        "url": None,
        "local_path": "data/videos/local_space.mp4",
        "note": "локальный: космос и ракета, речь про запуск",
    },
    {
        "id": "local_animals",
        "url": None,
        "local_path": "data/videos/local_animals.mp4",
        "note": "локальный: животные в лесу, речь про природу",
    },
    {
        "id": "local_sports",
        "url": None,
        "local_path": "data/videos/local_sports.mp4",
        "note": "локальный: футбол, речь про спорт",
    },
]
