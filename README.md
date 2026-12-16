# Omniventory README

Omniventory - the dead simple inventory tracking system for the rest of us.

## Basic data model / mental model

Omniventory keeps track of your stuff. Whatever object you have, it is stored somewhere where you can find it again (Shelf, Room, Box, whatever) - a container. A container can not just hold stuff, it can be stored in other containers as well (_a Box can be put in a Room - and the room usually belongs to a house, unless you're one of the lucky few that own a bunker somewhere_) and contain
other containers in turn (_containerception!_).

Anyway that's basically it. "Stuff" is called an SKU (Stock Keeping Unit) and you may have more than one of it (what good is a single screw after all?) in a container, and it may have some attributes, but that's for later.

## Minimum requirements

+ python 3
+ podman-compose
+ no root (will refuse to run under root)

## Getting started 

1. Clone this repo
2. `python3 scripts/setup.py`. This will interactively guide you through installation


## Current design decisions

These decisions are not set in stone, but are what guides Omniventory development currently.

- single user
- not internet-reachable
- keep it simple, stupid
- things (SKU) are always kept in a container (box, drawer, magazine, room,...) somewhere
- a container can contain other containers, and things (SKU) at the same time (a house, for example)

## Architecture

Omniventory consists of three major parts:

1. The core, consisting of a database and a REST API
2. A reverse proxy to handle all that pesky HTTP stuff
3. Various clients:
   - web client hosted on the same box, or somewhere else (and multiple ones at that)
   - mobile phone client
   - various others coming the future, who knows

1 & 2 are intended to run on the same box.