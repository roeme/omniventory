# Omniventory README

Omniventory - the dead simple inventory tracking system for the rest of us

# Data model


# Current design decisions

These decisions are not set in stone, but are what guides Omniventory development currently.

- single user
- not internet-reachable
- keep it simple, stupid
- things are always kept in a container (box, drawer, magazine, room,...) somwhere
- container and can contain other containers, and things at the same time (a house, for example)

# Architecture

Omniventory consists of three major parts:

1. The core, consisting of a database and a REST API
2. A reverse proxy to handle all that pesky HTTP stuff
3. Various clients:
   - web client hosted on the same box, or somewhere else (and multiple ones at that)
   - mobile phone client
   - various others coming the future, who knows
