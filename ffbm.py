#!/usr/bin/env python

import argparse
import sys
import sqlite3

from os.path import expanduser, exists


FIREFOX_DB_FILE_PATH = expanduser('~/Library/Application Support/Firefox/Profiles/b3apex8x.default-release/places.sqlite')


class MozPlace:
    def __init__(self, url):
        self.url = url
        self.title = ''
        self.tags = []
        self.dir = None

    def __repr__(self):
        return 'MozPlace(title={}, url={}, tags={}, dir={})'.format(repr(self.title), repr(self.url), repr(self.tags), self.dir)


def main():
    parser = argparse.ArgumentParser(description='Firefox bookmark parser')
    parser.add_argument('-o', '--output', default='title')
    parser.add_argument('--obj', action='store_true')
    parser.add_argument('--sort', choices=['title', 'url', 'dir'], default='title')
    parser.add_argument('filters', nargs='*')
    args = parser.parse_intermixed_args()

    if not exists(FIREFOX_DB_FILE_PATH):
        print(FIREFOX_DB_FILE_PATH, 'does not exist')
        sys.exit(1)

    filters = {
            'title': [],
            'url': [],
            'tag': [],
            'dir': [],
            'any': [],
            '!title': [],
            '!url': [],
            '!tag': [],
            '!dir': [],
            '!any': [],
            }
    for f in args.filters:
        prefixed = False
        for prefix in filters.keys():
            if f.startswith((prefix + ':', prefix + '=')):
                filters[prefix] += f[len(prefix + '='):].split(',')
                prefixed = True
                break
            elif f.startswith(prefix + '!='):
                filters['!' + prefix] += f[len(prefix + '!='):].split(',')
                prefixed = True
                break

        if not prefixed:
            filters['any'] += f.split(',')

    con = sqlite3.connect('file:' + FIREFOX_DB_FILE_PATH + '?immutable=1')
    cur = con.cursor()

    # cur.execute('''SELECT moz_bookmarks.title, moz_places.url
    #             FROM moz_places INNER JOIN moz_bookmarks
    #             ON moz_places.id=moz_bookmarks.fk
    #             AND moz_bookmarks.title is not NULL AND moz_bookmarks.title != "";''')

    places = {}
    # cur.execute('''SELECT id, url
    #             FROM moz_places
    #             ''')
    cur.execute('''SELECT moz_places.id, moz_places.url
                FROM moz_places INNER JOIN moz_bookmarks
                ON moz_places.id=moz_bookmarks.fk
                AND moz_bookmarks.title is not NULL AND moz_bookmarks.title != ""
                ''')
    for row in cur.fetchall():
        places[row[0]] = MozPlace(row[1])
        if args.output == '-':
            print(row)

    tags = {}
    folders = {}
    cur.execute('''SELECT id, type, fk, parent, title
                FROM moz_bookmarks
                ''')
    rows = cur.fetchall()
    from collections import namedtuple
    ROW = namedtuple('ROW', ('id', 'type', 'fk', 'parent', 'title'))
    for row in rows:
        r = ROW(*row)
        if r.fk and r.fk not in places:
            continue
        elif args.output == '-':
            print(r)
        elif r.type == 2 and r.parent != 4: # a folder
            folders[r.id] = (r.title, r.parent)
        elif r.parent == 4: # a tag entry
            tags[r.id] = r.title
        elif r.fk and r.title is not None: # a title entry
            places[r.fk].title = r.title
            places[r.fk].dir = r.parent
        elif r.title is None and r.fk: # a relation entry
            if r.parent in tags:
                places[r.fk].tags.append(tags[r.parent])

    for place in places.values():
        if place.dir:
            dir_nodes = []
            probe = place.dir
            while probe in folders:
                dir_nodes.append(folders[probe][0])
                probe = folders[probe][1]
            place.dir = '/'.join(dir_nodes[::-1])

    if args.output == '-':
        sys.exit()

    if not rows:
        sys.exit(1)

    def filter_place(place):
        for keyword in filters['title']:
            if keyword.lower() not in place.title.lower():
                return False
        for keyword in filters['!title']:
            if keyword.lower() in place.title.lower():
                return False

        for keyword in filters['url']:
            if keyword.lower() not in place.url.lower():
                return False
        for keyword in filters['!url']:
            if keyword.lower() in place.url.lower():
                return False

        for keyword in filters['tag']:
            if not place.tags:
                return False
            if keyword.lower() not in '|'.join(place.tags).lower():
                return False
        for keyword in filters['!tag']:
            if keyword.lower() in '|'.join(place.tags).lower():
                return False

        for keyword in filters['dir']:
            if keyword.lower() not in place.dir.lower():
                return False
        for keyword in filters['!dir']:
            if keyword.lower() in place.dir.lower():
                return False

        for keyword in filters['any']:
            if (keyword.lower() not in place.title.lower() and
                keyword.lower() not in place.url.lower() and
                keyword.lower() not in '|'.join(place.tags).lower()):
                return False

        return True

    for place in sorted(places.values(), key=lambda x: getattr(x, args.sort).lower()):
        if filter_place(place):
            if args.obj:
                print(place)
            elif args.output in ('place', 'obj'):
                print(place)
            elif args.output == 'title':
                print(place.title)
            elif args.output == 'url':
                print(place.url)
            elif args.output == 'tags':
                print(','.join(place.tags))
            else:
                print(args.output.format(title=place.title, url=place.url, tags=','.join(place.tags), place=place, obj=place))


if __name__ == '__main__':
    main()


# #!/usr/bin/env sh
#
# if [ -z "$1" ]; then
#     exit 1
# fi
#
# FIREFOX_DB_FILE_PATH="${HOME}"'/Library/Application Support/Firefox/Profiles/b3apex8x.default-release/places.sqlite'
#
# sqlite3 'file:'"${FIREFOX_DB_FILE_PATH}"'?immutable=1'\
#     'SELECT moz_bookmarks.title
#     FROM moz_places INNER JOIN moz_bookmarks
#     ON moz_places.id = moz_bookmarks.fk
#     WHERE moz_places.url = "'$1'"
#     AND moz_bookmarks.title is not NULL AND moz_bookmarks.title != "";'
