#!/usr/bin/env python3
"""
Planning Poker Client
Terminal client for planning poker sessions
"""

import asyncio
import json
import websockets
import sys
import select
from typing import Optional
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box
import pyperclip


class PlanningPokerClient:
    def __init__(self, user_name: Optional[str] = None, session_id: Optional[str] = None):
        self.console = Console()
        self.websocket: Optional[websockets.WebSocketClientProtocol] = None
        self.session_id: Optional[str] = None
        self.user_id: Optional[str] = None
        self.is_moderator = False
        self.session = None
        self.running = True
        self.pending_update = False  # Flag to indicate if there's a pending update
        self.last_display_state = None  # Track last displayed state
        self.user_name = user_name  # Pre-provided user name from CLI
        self.cli_session_id = session_id  # Pre-provided session ID from CLI

        self.voting_options = ["0.5", "1", "2", "3", "5", "8", "?", "☕"]

    async def connect(self, host: str = "localhost", port: int = 8765):
        """Connect to the planning poker server"""
        uri = f"ws://{host}:{port}"
        try:
            self.websocket = await websockets.connect(uri)
            return True
        except Exception as e:
            self.console.print(f"[red]Failed to connect to server: {e}[/red]")
            return False

    async def send_message(self, message: dict):
        """Send a message to the server"""
        if self.websocket:
            await self.websocket.send(json.dumps(message))

    async def receive_messages(self):
        """Receive and handle messages from the server"""
        try:
            async for message in self.websocket:
                data = json.loads(message)
                await self.handle_server_message(data)
        except websockets.exceptions.ConnectionClosed:
            self.console.print("[red]Disconnected from server[/red]")
            self.running = False
        except Exception as e:
            self.console.print(f"[red]Error receiving message: {e}[/red]")
            self.running = False

    async def handle_server_message(self, message: dict):
        """Handle incoming message from server"""
        msg_type = message.get("type")

        if msg_type == "session_created":
            self.session_id = message["session_id"]
            self.user_id = message["user_id"]
            self.session = message["session"]
            self.is_moderator = True
            self.show_session_created(message)
        elif msg_type == "session_joined":
            self.session_id = message["session"]["id"]
            self.user_id = message["user_id"]
            self.session = message["session"]
            self.is_moderator = self.session["moderator_id"] == self.user_id
            self.show_session_joined(message)
        elif msg_type == "user_joined":
            self.session["users"][message["user"]["id"]] = message["user"]
            self.show_user_joined(message)
        elif msg_type == "user_left":
            if message["user_id"] in self.session["users"]:
                del self.session["users"][message["user_id"]]
            self.show_user_left(message)
        elif msg_type == "user_voted":
            user_id = message["user"]["id"]
            if user_id in self.session["users"]:
                self.session["users"][user_id] = message["user"]
            self.show_user_voted(message)
        elif msg_type == "session_updated":
            self.session = message["session"]
            self.show_session_updated(message)
        elif msg_type == "moderator_changed":
            self.session["moderator_id"] = message["moderator_id"]
            self.is_moderator = self.session["moderator_id"] == self.user_id
            self.show_moderator_changed(message)
        elif msg_type == "error":
            self.console.print(f"[red]Error: {message['message']}[/red]")

    def show_session_created(self, message: dict):
        """Display session created message"""
        session_id = message['session_id']

        # Copy session ID to clipboard
        try:
            pyperclip.copy(session_id)
            clipboard_msg = "\n[green]✓ Session ID copied to clipboard![/green]"
        except Exception as e:
            clipboard_msg = "\n[yellow]⚠ Could not copy to clipboard[/yellow]"

        self.console.clear()
        panel = Panel(
            f"[green]Session created![/green]\n\n"
            f"Session ID: [bold cyan]{session_id}[/bold cyan]\n"
            f"Share this ID with your team members.{clipboard_msg}\n"
            f"[yellow]Press Enter to continue...[/yellow]",
            title="Success",
            border_style="green"
        )
        self.console.print(panel)
        input()  # Wait for user to acknowledge
        self.show_session_state(clear_screen=True)

    def show_session_joined(self, message: dict):
        """Display session joined message"""
        self.console.clear()
        panel = Panel(
            f"[green]Joined session![/green]\n\n"
            f"Session: [bold]{message['session']['name']}[/bold]\n"
            f"Session ID: [cyan]{message['session']['id']}[/cyan]\n"
            f"[yellow]Press Enter to continue...[/yellow]",
            title="Success",
            border_style="green"
        )
        self.console.print(panel)
        input()  # Wait for user to acknowledge
        self.show_session_state(clear_screen=True)

    def show_user_joined(self, message: dict):
        """Display user joined message"""
        self.show_session_state()

    def show_user_left(self, message: dict):
        """Display user left message"""
        self.show_session_state()

    def show_user_voted(self, message: dict):
        """Display user voted message"""
        self.show_session_state()

    def show_session_updated(self, message: dict):
        """Display session updated message"""
        self.show_session_state()

    def show_moderator_changed(self, message: dict):
        """Display moderator changed message"""
        self.show_session_state()

    def show_session_state(self, clear_screen: bool = False):
        """Display the current session state"""
        if not self.session:
            return

        # Create a hash of the current state to detect changes
        import hashlib
        state_str = json.dumps(self.session, sort_keys=True)
        current_state_hash = hashlib.md5(state_str.encode()).hexdigest()

        # Only update if state has changed
        if self.last_display_state == current_state_hash and not clear_screen:
            return

        self.last_display_state = current_state_hash

        # Clear screen and redraw
        self.console.clear()

        # Header
        header = Panel(
            f"[bold cyan]{self.session['name']}[/bold cyan] | "
            f"ID: [yellow]{self.session['id']}[/yellow]",
            style="bold blue"
        )
        self.console.print(header)

        # Show statistics when votes are revealed
        if self.session["votes_revealed"]:
            stats_lines = []
            if self.session.get("average") is not None:
                stats_lines.append(f"[bold]Average:[/bold] [green]{self.session['average']}[/green]")
            if self.session.get("agreement_percentage") is not None:
                stats_lines.append(f"[bold]Agreement:[/bold] [green]{self.session['agreement_percentage']}%[/green]")

            if stats_lines:
                stats_panel = Panel(
                    "\n".join(stats_lines),
                    title="Statistics",
                    border_style="green"
                )
                self.console.print(stats_panel)

        # Participants table
        table = Table(title="Participants", box=box.ROUNDED)
        table.add_column("Name", style="cyan")
        table.add_column("Vote", justify="center")
        table.add_column("Status", justify="center")

        for user_id, user in self.session["users"].items():
            is_moderator = user_id == self.session["moderator_id"]
            name = f"{user['name']} {'(mod)' if is_moderator else ''}"

            if self.session["votes_revealed"]:
                vote = user["vote"] if user["vote"] else "-"
            else:
                vote = "✓" if user["vote"] else "○"

            status = "[green]Voted[/green]" if user["vote"] else "[yellow]Pending[/yellow]"

            table.add_row(name, str(vote), status)

        participants_panel = Panel(table, title="Participants", border_style="blue")
        self.console.print(participants_panel)

        # Show moderator controls if applicable
        if self.is_moderator:
            self.show_moderator_controls()

        # Show voting options
        self.show_voting_options()

        # Show command prompt
        self.console.print("\n[bold cyan]Command (h for help, q to quit):[/bold cyan] ", end="")

    def show_moderator_controls(self):
        """Show moderator-specific controls"""
        controls = Panel(
            "[bold cyan]Moderator Commands:[/bold cyan]\n"
            "[yellow]r[/yellow] - Reveal votes\n"
            "[yellow]e[/yellow] - Reset votes",
            title="Controls",
            border_style="yellow"
        )
        self.console.print(controls)

    def show_voting_options(self):
        """Display voting options"""
        self.console.print("\n[bold cyan]Vote:[/bold cyan]")
        for i, option in enumerate(self.voting_options, 1):
            self.console.print(f"  [yellow]{i}[/yellow] - {option}")

    async def show_main_menu(self):
        """Show the main menu"""
        # If session ID is provided via CLI, auto-join
        if self.cli_session_id:
            self.console.print(f"[cyan]Joining session {self.cli_session_id.upper()}...[/cyan]")
            await self.join_session_flow()
            return

        self.console.clear()
        panel = Panel(
            "[bold cyan]Planning Poker Terminal[/bold cyan]\n\n"
            "[yellow]1[/yellow] - Create new session\n"
            "[yellow]2[/yellow] - Join existing session\n"
            "[yellow]q[/yellow] - Quit",
            title="Main Menu",
            border_style="cyan"
        )
        self.console.print(panel)

        while True:
            choice = input("\nSelect option: ").strip().lower()

            if choice == "1":
                await self.create_session_flow()
                break
            elif choice == "2":
                await self.join_session_flow()
                break
            elif choice == "q":
                self.running = False
                break
            else:
                self.console.print("[red]Invalid option[/red]")

    async def create_session_flow(self):
        """Handle creating a new session"""
        session_name = input("Session name (press Enter for default): ").strip() or "Planning Poker Session"

        # Use pre-provided name if available, otherwise prompt
        if self.user_name:
            user_name = self.user_name
        else:
            user_name = input("Your name: ").strip() or "Moderator"

        await self.send_message({
            "type": "create_session",
            "session_name": session_name,
            "user_name": user_name
        })

        # Wait for session to be created
        for _ in range(10):  # Wait up to 10 seconds
            if self.session:
                return
            await asyncio.sleep(1)

    async def join_session_flow(self):
        """Handle joining an existing session"""
        # Use pre-provided session ID if available, otherwise prompt
        if self.cli_session_id:
            session_id = self.cli_session_id.upper()
        else:
            session_id = input("Enter session ID: ").strip().upper()

        # Use pre-provided name if available, otherwise prompt
        if self.user_name:
            user_name = self.user_name
        else:
            user_name = input("Your name: ").strip() or "User"

        await self.send_message({
            "type": "join_session",
            "session_id": session_id,
            "user_name": user_name
        })

        # Wait for session to be joined
        for _ in range(10):  # Wait up to 10 seconds
            if self.session:
                return
            await asyncio.sleep(1)

    async def handle_commands(self):
        """Handle user commands during the session with non-blocking input"""
        # Show initial state
        self.show_session_state(clear_screen=True)

        while self.running and self.session:
            try:
                # Non-blocking input check with timeout
                # Use select to check if input is available
                if select.select([sys.stdin], [], [], 0.1)[0]:
                    command = sys.stdin.readline().strip().lower()

                    if command == "q":
                        await self.send_message({"type": "leave_session"})
                        self.running = False
                        break
                    elif command == "h":
                        self.show_help()
                        self.show_session_state(clear_screen=True)
                    elif command == "r" and self.is_moderator:
                        await self.send_message({"type": "reveal_votes"})
                    elif command == "e" and self.is_moderator:
                        await self.send_message({"type": "reset_votes"})
                    elif command.isdigit():
                        vote_index = int(command) - 1
                        if 0 <= vote_index < len(self.voting_options):
                            vote = self.voting_options[vote_index]
                            await self.send_message({
                                "type": "vote",
                                "vote": vote
                            })
                    elif command:  # Non-empty but unrecognized
                        pass  # Ignore invalid commands

                # Small sleep to prevent CPU spinning
                await asyncio.sleep(0.05)

            except EOFError:
                # Handle Ctrl+D
                self.running = False
                break
            except Exception as e:
                # Handle any other errors
                pass

    def show_help(self):
        """Show help information"""
        help_text = """
[bold cyan]Available Commands:[/bold cyan]

[yellow]1-8[/yellow] - Cast your vote
[yellow]h[/yellow] - Show this help
[yellow]q[/yellow] - Leave session

[bold yellow]Moderator only:[/bold yellow]
[yellow]r[/yellow] - Reveal all votes
[yellow]e[/yellow] - Reset votes

[green]Display updates automatically when state changes[/green]
        """
        self.console.print(help_text)

    async def run(self, host: str = "localhost", port: int = 8765):
        """Run the client"""
        if not await self.connect(host, port):
            return

        # Start message receiver in background
        receive_task = asyncio.create_task(self.receive_messages())

        try:
            await self.show_main_menu()

            if self.session:
                await self.handle_commands()
        except KeyboardInterrupt:
            self.console.print("\n[yellow]Interrupted by user[/yellow]")
        finally:
            if self.websocket:
                await self.websocket.close()
            receive_task.cancel()
            self.console.print("[green]Goodbye![/green]")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Planning Poker Client")
    parser.add_argument("--host", default="localhost", help="Server host (default: localhost)")
    parser.add_argument("--port", type=int, default=8765, help="Server port (default: 8765)")
    parser.add_argument("--name", help="Your name (optional, will prompt if not provided)")
    parser.add_argument("--session-id", help="Session ID to join (optional, will show menu if not provided)")
    args = parser.parse_args()

    client = PlanningPokerClient(user_name=args.name, session_id=args.session_id)
    asyncio.run(client.run(host=args.host, port=args.port))


if __name__ == "__main__":
    main()