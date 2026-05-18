# Planning Poker Terminal

A terminal-based Planning Poker application for Agile/Scrum teams. This application allows team members to estimate user stories collaboratively from their terminals using a client-server architecture.

## Features

- **Terminal-based interface** - Works entirely in the terminal
- **Real-time collaboration** - Multiple users can connect and vote simultaneously
- **Client-server architecture** - Host the server anywhere, clients connect remotely
- **Session management** - Create sessions, invite team members via session ID
- **Moderator controls** - Reveal votes, reset voting
- **Voting options** - 0.5, 1, 2, 3, 5, 8, ?, ☕
- **Live status updates** - See who has voted and who hasn't
- **Statistics** - When votes are revealed, shows average and agreement percentage
- **Clipboard integration** - Session ID automatically copied to clipboard when created

## Installation

1. Clone this repository:
```bash
git clone <repository-url>
cd planning-poker-terminal
```

2. Create a virtual environment and install dependencies:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

### Starting the Server

First, activate the virtual environment:
```bash
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

Start the server on your desired host and port:

```bash
# Default: localhost on port 8765
python server.py

# Custom host and port
python server.py --host 0.0.0.0 --port 8765
```

The server will display:
```
Planning Poker Server starting on 0.0.0.0:8765
Server running at ws://0.0.0.0:8765
```

### Running the Client

Open a new terminal, activate the virtual environment, and connect to the server:

```bash
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Default: localhost on port 8765
python client.py

# Connect to remote server
python client.py --host your-server.com --port 8765

# Specify your name directly (skip prompt)
python client.py --name "Alice"

# Join a specific session directly (skip menu)
python client.py --session-id "ABC123"

# Combine options for quick join
python client.py --host your-server.com --port 8765 --name "Bob" --session-id "ABC123"
```

### CLI Parameters

The client supports the following command-line parameters:

- `--host` - Server host (default: localhost)
- `--port` - Server port (default: 8765)
- `--name` - Your name (skips name prompt)
- `--session-id` - Session ID to join (skips main menu and auto-joins)

### Creating a Session

1. Run the client and select option **1** to create a new session
2. Enter a session name (or press Enter for the default)
3. Enter your name (you'll be the moderator), or skip this by using `--name` parameter
4. The **Session ID** will be automatically copied to your clipboard
5. Share the Session ID with your team members (they can paste it to join)

### Joining a Session

1. Run the client and select option **2** to join an existing session
2. Enter the **Session ID** provided by the moderator
3. Enter your name, or skip this by using `--name` parameter

### Voting

Once in a session, use the number keys to cast your vote:
- **1** - 0.5
- **2** - 1
- **3** - 2
- **4** - 3
- **5** - 5
- **6** - 8
- **7** - ?
- **8** - ☕

### Commands

**All users:**
- `h` - Show help
- `q` - Leave session

**Moderator only:**
- `r` - Reveal all votes
- `e` - Reset votes for a new round

**Note:** The display updates automatically when other users join, vote, or when the moderator reveals/resets votes.

### Statistics

When the moderator reveals votes, the following statistics are calculated and displayed:

- **Average**: The arithmetic mean of all numeric votes (0.5, 1, 2, 3, 5, 8). Non-numeric votes (?, ☕) are excluded from the average calculation.
- **Agreement Percentage**: The percentage of team members who voted for the most common value. For example, if 3 out of 5 people voted "3", the agreement is 60%.

These statistics help teams understand the level of consensus and make informed decisions about story point estimates.

## Architecture

The application uses a client-server architecture with WebSocket communication:

- **Server** (`server.py`): Manages sessions, handles client connections, broadcasts state changes
- **Client** (`client.py`): Provides terminal UI, handles user input, displays real-time updates

## Session Flow

1. Moderator creates a session and shares the Session ID
2. Team members join using the Session ID
3. All participants cast their votes
4. Moderator reveals votes when everyone has voted
5. Team discusses the results
6. Moderator resets votes for the next round

## Remote Deployment

To host the server for remote access:

1. Deploy the server to a VPS or cloud provider
2. Ensure the port (default 8765) is open in your firewall
3. Use the server's public IP or domain when connecting clients:
   ```bash
   python client.py --host your-server.com --port 8765
   ```

## Example Session

![Start session](assets/readme-1.png)
![Session created](assets/readme-2.png)
![Voting](assets/readme-3.png)
![Reveal votes](assets/readme-4.png)


```zsh
Server terminal:
[12:19:29] New client connected
[12:19:52] Session created: 3JGEHF by Thomas More
[12:20:05] Session YWVWGL deleted (empty)
[12:20:05] Dave left session YWVWGL
[12:20:05] Client disconnected
[12:20:09] New client connected
[12:20:09] Dave joined session 3JGEHF
[12:20:22] Dave voted in session 3JGEHF
[12:20:23] Thomas More voted in session 3JGEHF
[12:20:34] Votes revealed in session 3JGEHF
[12:20:50] Votes reset in session 3JGEHF
```



## Requirements

- Python 3.7+
- websockets
- rich

## License

MIT License