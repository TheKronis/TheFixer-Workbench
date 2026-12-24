# Multiplayer for The Fixer

Play your own story, together. Everyone keeps their own save and their own story, but you share the world:

- **See each other.** When you're in the same place, the other players stand in the room with you, wearing exactly what they're wearing in their game (including clothes from mods).
- **Chat** in the Multiplayer panel. New messages pop up at the top right.
- **Wave, give items, give money.** Click another player in the room (or **Give...** in the panel).
- **Know where everyone is.** The panel lists each player's place and in-game time.

Quests and the story stay your own: The Fixer is written for one main character, so each player plays theirs.

Needs **Workbench 0.5.2 or newer**. Works with The Fixer 0.3.6.04, 0.3.6.57 and 0.3.7.0.

## Install

1. Install Workbench (`game/mods/00_workbench`).
2. Copy `game/mods/Multiplayer` into your game's `game/mods/`.
3. Start the game. The Mods screen lists Multiplayer; the action bar on the map has a **Multiplayer** button (two people).

Everyone who plays together needs Multiplayer, and ideally the same game version and the same mods. If not, places or items one of you has may not exist for the other: the panel warns you, and gifts of items the other game doesn't have come back to you.

## Play

**The host:**

1. Load your game, open **Multiplayer** from the action bar.
2. Type your name (and a password, if you like), then **Host a game**.
3. Give the others your address. The panel shows your address on your home network. Players elsewhere need either:
   - your public address, with port **47655** forwarded to your PC on your router; or
   - a private network app like **Tailscale** or **ZeroTier**: everyone installs it and joins your network, and you give them your Tailscale/ZeroTier address. No port forwarding needed. This is the easiest and safest way over the internet.
4. Windows may ask whether The Fixer may use the network: allow it on private networks.

**Everyone else:** open **Multiplayer**, type your name (and the host's password), type the host's address, **Join**. A different port goes after the address: `192.168.1.20:50000`.

**Stop hosting** ends the game for everyone; **Leave** just for you.

## Good to know

- **What's shared:** your name, a picture of your character, which place you're in and your in-game time, and what you type in chat. Nothing else from your save leaves your PC.
- Play with people you trust. The connection isn't encrypted and the password is only a door lock against strangers who find the port. Over the internet, Tailscale or ZeroTier encrypt for you.
- Up to 8 players.
- Gifts are put away when you're on the map, not in the middle of a scene; they wait until then.
- Your picture is sent again whenever your look changes (outfit, colours, hair...), a moment after the change.
- Reloading (Shift+R) and loading a save keep you connected. Quitting the game, or switching Multiplayer off in the Mods screen, disconnects you.

## How it works

`mp_net.rpy`: the network part. The host runs a small server inside the game; messages are lines of JSON (plain data, never code), passed on by the host. It runs in its own Python module, so it survives reloads.

`mp_game.rpy`: what's sent and received. Your character picture is the game's own `pc` image rendered twice (over black and over white) to get its transparency, then sent as a PNG. Gifts are taken from you first and given back if the other game can't take them.

`mp_screens.rpy`: the panel, the other players in the room, the gift menu and the notifications. Text from other players is shown with Ren'Py's text tags and `[variables]` turned off.

Licence: MIT, like Workbench.
