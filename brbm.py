#!/usr/bin/env python

import argparse
import sys
import json
import pickle

from pathlib import Path

from os.path import expanduser, exists, getmtime


BRAVE_DATA_DIR = Path(expanduser('~/Library/Application Support/BraveSoftware/Brave-Browser'))
CACHE_DIR = Path(expanduser('~/.cache/bm'))


class BookmarkEntry:
    def __init__(self, url):
        self.url = url
        self.title = ''
        self.tags = []
        self.dir = None

    def __repr__(self):
        return 'BookmarkEntry(title={}, url={}, tags={}, dir={})'.format(repr(self.title), repr(self.url), repr(self.tags), self.dir)


def main():
    parser = argparse.ArgumentParser(description='Firefox bookmark parser')
    parser.add_argument('-o', '--output', default='title')
    parser.add_argument('--sort', choices=['title', 'url', 'dir'], default='title')
    parser.add_argument('--profile', nargs='?')
    parser.add_argument('--which', action='store_true')
    parser.add_argument('filters', nargs='*')
    args = parser.parse_intermixed_args()

    if not BRAVE_DATA_DIR.exists():
        print(BRAVE_DATA_DIR, 'does not exist')
        sys.exit(1)

    # Search for profile
    profile_names = {}
    if not args.profile:
        profile_folder = 'Default'
    else:
        profile_folder = None
        for d in BRAVE_DATA_DIR.iterdir():
            if d.name in ('System Profile', 'Guest Profile'):
                continue

            pref_file = d / 'Preferences'
            if not pref_file.exists():
                continue

            with open(pref_file) as f:
                pref = json.load(f)

            name = pref.get('profile', {}).get('name')
            if name:
                profile_names[name] = d

            if name.lower() != args.profile.lower():
                continue

            profile_folder = d.name
            break

    if not profile_folder:
        print(f'Profile [{args.profile}] does not exist')
        print('Available profiles:')
        for name in profile_names:
            print(f'    {name}')
        sys.exit(1)

    bookmark_fpath = BRAVE_DATA_DIR / profile_folder / 'Bookmarks'
    if not bookmark_fpath.exists():
        print(bookmark_fpath, 'does not exist')
        sys.exit(1)

    if args.which:
        print(bookmark_fpath)
        sys.exit(0)

    # Read bookmark file under the profile
    pickle_fpath = CACHE_DIR / profile_folder

    bookmarks = {}

    # Check if we have DB cache
    if pickle_fpath.exists() and getmtime(bookmark_fpath) < getmtime(pickle_fpath):
        try:
            with open(pickle_fpath, 'rb') as f:
                bookmarks = pickle.load(f)
        except:
            pass

    if not bookmarks:
        with open(bookmark_fpath) as f:
            db = json.load(f)

        def walk(tree, path, bookmarks):
            if tree['type'] == 'folder':
                for subtree in tree['children']:
                    walk(subtree, path + [tree['name']], bookmarks)
            elif tree['type'] == 'url':
                entry = BookmarkEntry(tree['url'])
                entry.title = tree['name']
                entry.dir = '/'.join(path)
                bookmarks[tree['guid']] = entry

        walk(db['roots']['bookmark_bar'], [''], bookmarks)

        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        with open(pickle_fpath, 'wb') as f:
            pickle.dump(bookmarks, f)

    if not bookmarks:
        sys.exit(1)

    # Parse filters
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

    def filter_entry(bookmark_entry):
        for keyword in filters['title']:
            if keyword.lower() not in bookmark_entry.title.lower():
                return False
        for keyword in filters['!title']:
            if keyword.lower() in bookmark_entry.title.lower():
                return False

        for keyword in filters['url']:
            if keyword.lower() not in bookmark_entry.url.lower():
                return False
        for keyword in filters['!url']:
            if keyword.lower() in bookmark_entry.url.lower():
                return False

        for keyword in filters['tag']:
            if not bookmark_entry.tags:
                return False
            if keyword.lower() not in '|'.join(bookmark_entry.tags).lower():
                return False
        for keyword in filters['!tag']:
            if keyword.lower() in '|'.join(bookmark_entry.tags).lower():
                return False

        for keyword in filters['dir']:
            if keyword.lower() not in bookmark_entry.dir.lower():
                return False
        for keyword in filters['!dir']:
            if keyword.lower() in bookmark_entry.dir.lower():
                return False

        for keyword in filters['any']:
            if (keyword.lower() not in bookmark_entry.title.lower() and
                keyword.lower() not in bookmark_entry.url.lower() and
                keyword.lower() not in '|'.join(bookmark_entry.tags).lower()):
                return False

        return True

    for bookmark_entry in sorted(bookmarks.values(), key=lambda x: getattr(x, args.sort).lower()):
        if filter_entry(bookmark_entry):
            if args.output in ('bookmark_entry', 'obj'):
                print(bookmark_entry)
            elif args.output == 'tags':
                print(','.join(bookmark_entry.tags))
            elif hasattr(bookmark_entry, args.output):
                print(getattr(bookmark_entry, args.output))
            else:
                print(args.output.format(
                    title=bookmark_entry.title,
                    url=bookmark_entry.url,
                    tags=','.join(bookmark_entry.tags),
                    dir=bookmark_entry.dir,
                    bookmark_entry=bookmark_entry,
                    obj=bookmark_entry))


if __name__ == '__main__':
    main()
