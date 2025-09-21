#!/usr/bin/env python3
"""
TicTacToe Server - Run this first
Save as: server.py
Run with: python server.py
"""

import socket
import threading
import json
import time

class TicTacToeServer:
    def __init__(self, host='0.0.0.0', port=5555):
        self.host = host
        self.port = port
        self.server_socket = None
        self.clients = {}   # username -> { socket, status, game_id }
        self.games = {}     # game_id -> game dict
        self.running = True

    def start(self):
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

            print(f"Binding to {self.host}:{self.port}...")
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(5)

            print("=" * 50)
            print("🚀 TicTacToe Server STARTED successfully!")
            print(f"📡 Server listening on: {self.host}:{self.port}")
            print("⏳ Waiting for client connections...")
            print("💡 Clients can connect using this server info")
            print("🛑 Press Ctrl+C to stop the server")
            print("=" * 50)

            while self.running:
                try:
                    client_socket, address = self.server_socket.accept()
                    print(f"🔌 NEW CONNECTION from {address[0]}:{address[1]}")

                    client_thread = threading.Thread(
                        target=self.handle_client,
                        args=(client_socket, address),
                        daemon=True
                    )
                    client_thread.start()

                except socket.error as e:
                    if self.running:
                        print(f"Socket error: {e}")
                    break

        except Exception as e:
            print(f"❌ Server startup error: {e}")
            print("💡 Make sure port 5555 is not already in use")
        finally:
            self.cleanup()

    def cleanup(self):
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        print("\n🛑 Server stopped gracefully")

    def handle_client(self, client_socket, address):
        user_id = None
        try:
            print(f"👤 Handling client: {address}")

            while self.running:
                try:
                    message = client_socket.recv(4096).decode('utf-8')
                    if not message:
                        print(f"📤 Client {address} disconnected")
                        break

                    # Note: client may send raw JSON per message. If you plan to send multiple JSONs,
                    # consider adding newline separators and parsing accordingly.
                    print(f"📨 From {address}: {message}")
                    data = json.loads(message)
                    response = self.process_message(data, client_socket)

                    if response:
                        response_json = json.dumps(response)
                        print(f"📤 To {address}: {response_json}")
                        try:
                            client_socket.send(response_json.encode('utf-8'))
                        except:
                            pass

                        # Track user_id for cleanup after login success
                        if (response.get('type') == 'login' and
                                response.get('status') == 'success'):
                            user_id = response.get('user_id')

                except json.JSONDecodeError:
                    print(f"⚠️ Invalid JSON from {address}")
                    error_response = {'type': 'error', 'message': 'Invalid JSON'}
                    try:
                        client_socket.send(json.dumps(error_response).encode('utf-8'))
                    except:
                        pass
                except socket.error as e:
                    print(f"🔌 Socket error with {address}: {e}")
                    break
                except Exception as e:
                    print(f"❌ Error handling {address}: {e}")
                    break

        except Exception as e:
            print(f"❌ Client handler error for {address}: {e}")
        finally:
            # Cleanup client
            if user_id and user_id in self.clients:
                print(f"🧹 Cleaning up user: {user_id}")
                # Notify other clients
                for client_name, client_info in list(self.clients.items()):
                    if client_name != user_id:
                        try:
                            client_info['socket'].send(json.dumps({
                                'type': 'user_left',
                                'user_id': user_id
                            }).encode('utf-8'))
                        except:
                            pass
                # Remove from clients
                del self.clients[user_id]

            try:
                client_socket.close()
            except:
                pass
            print(f"🔌 Connection with {address} closed")

    def process_message(self, data, client_socket):
        message_type = data.get('type')
        user_id = data.get('user_id')  # many client messages should include this
        print(f"🔄 Processing: {message_type} from {user_id}")

        if message_type == 'login':
            username = data.get('username')
            if not username:
                return {'type': 'login', 'status': 'error', 'message': 'Username required'}

            if username in self.clients:
                return {'type': 'login', 'status': 'error', 'message': 'Username already taken'}

            self.clients[username] = {
                'socket': client_socket,
                'status': 'online',
                'game_id': None
            }

            print(f"✅ User '{username}' logged in successfully")
            print(f"👥 Total users online: {len(self.clients)}")

            # Notify other users
            for client_name, client_info in self.clients.items():
                if client_name != username:
                    try:
                        client_info['socket'].send(json.dumps({
                            'type': 'user_joined',
                            'user_id': username
                        }).encode('utf-8'))
                    except:
                        pass

            return {
                'type': 'login',
                'status': 'success',
                'user_list': [{'name': u, 'status': self.clients[u]['status']} for u in self.clients],
                'user_id': username
            }

        elif message_type == 'get_users':
            users = [{'name': u, 'status': self.clients[u]['status']} for u in self.clients]
            print(f"📋 Sending user list: {[u['name'] for u in users]}")
            return {
                'type': 'user_list',
                'users': users
            }

        elif message_type == 'invite':
            opponent = data.get('opponent')
            if not opponent or opponent not in self.clients:
                return {'type': 'invite', 'status': 'error', 'message': 'User not found'}

            print(f"🎮 {user_id} inviting {opponent} to play")

            # Send invitation to opponent
            opponent_socket = self.clients[opponent]['socket']
            game_id = f"{user_id}_{opponent}_{int(time.time())}"
            invite_data = {
                'type': 'invite',
                'from': user_id,
                'game_id': game_id
            }
            try:
                opponent_socket.send(json.dumps(invite_data).encode('utf-8'))
                return {'type': 'invite', 'status': 'sent'}
            except:
                return {'type': 'invite', 'status': 'error', 'message': 'User not available'}

        elif message_type == 'invite_response':
            game_id = data.get('game_id')
            accepted = data.get('accepted')
            opponent = data.get('opponent')  # inviter's username

            print(f"🎯 Invite response: {user_id} {'accepted' if accepted else 'declined'}")

            if accepted and opponent in self.clients:
                # Create game with 4x4 board (16 cells)
                self.games[game_id] = {
                    'players': [opponent, user_id],  # inviter first => 'X'
                    'board': [''] * 16,
                    'current_player': opponent,      # inviter goes first
                    'status': 'active'
                }

                # Update player statuses
                self.clients[user_id]['game_id'] = game_id
                self.clients[user_id]['status'] = 'in_game'
                self.clients[opponent]['game_id'] = game_id
                self.clients[opponent]['status'] = 'in_game'

                print(f"🎮 Game started: {game_id}")
                print(f"⚔️ Players: {opponent} (X) vs {user_id} (O)")

                # Notify both players
                players = [opponent, user_id]
                for i, player in enumerate(players):
                    if player in self.clients:
                        player_socket = self.clients[player]['socket']
                        start_data = {
                            'type': 'game_start',
                            'game_id': game_id,
                            'players': players,
                            'your_symbol': 'X' if i == 0 else 'O'
                        }
                        try:
                            player_socket.send(json.dumps(start_data).encode('utf-8'))
                        except:
                            pass

                return {'type': 'invite_response', 'status': 'accepted'}
            else:
                # Notify inviter about decline
                if opponent in self.clients:
                    try:
                        opponent_socket = self.clients[opponent]['socket']
                        decline_data = {
                            'type': 'invite_response',
                            'status': 'declined',
                            'from': user_id
                        }
                        opponent_socket.send(json.dumps(decline_data).encode('utf-8'))
                    except:
                        pass
                return {'type': 'invite_response', 'status': 'declined'}

        elif message_type == 'move':
            game_id = data.get('game_id')
            position = data.get('position')

            if game_id not in self.games:
                return {'type': 'move', 'status': 'error', 'message': 'Game not found'}

            game = self.games[game_id]

            print(f"🎯 Move attempt: {user_id} at position {position}")

            # Validate move for 4x4 board
            if (game['current_player'] == user_id and
                position is not None and
                isinstance(position, int) and
                0 <= position < 16 and
                game['board'][position] == ''):

                # Determine symbol: players[0] is X, players[1] is O
                symbol = 'X' if game['players'][0] == user_id else 'O'
                game['board'][position] = symbol

                print(f"✅ Valid move: {symbol} at {position}")

                # Check for win or draw
                winner = self.check_winner(game['board'])
                if winner:
                    game['status'] = 'finished'
                    game['winner'] = winner
                    print(f"🏆 Game finished! Winner: {winner}")
                elif all(cell != '' for cell in game['board']):
                    game['status'] = 'draw'
                    print("🤝 Game is a draw!")
                else:
                    # Switch turns
                    current_index = game['players'].index(user_id)
                    next_index = 1 - current_index
                    game['current_player'] = game['players'][next_index]
                    print(f"🔄 Next turn: {game['current_player']}")

                # Notify both players about move
                for player in game['players']:
                    if player in self.clients:
                        player_socket = self.clients[player]['socket']
                        move_data = {
                            'type': 'move_made',
                            'position': position,
                            'symbol': symbol,
                            'current_player': game.get('current_player'),
                            'board': game['board'],
                            'game_status': game.get('status'),
                            'winner': game.get('winner')
                        }
                        try:
                            player_socket.send(json.dumps(move_data).encode('utf-8'))
                        except:
                            pass

                return {'type': 'move', 'status': 'success'}
            else:
                print(f"❌ Invalid move attempt")
                return {'type': 'move', 'status': 'error', 'message': 'Invalid move'}

        elif message_type == 'chat':
            game_id = data.get('game_id')
            message = data.get('message')

            if game_id not in self.games:
                return {'type': 'chat', 'status': 'error', 'message': 'Game not found'}

            game = self.games[game_id]
            print(f"💬 Chat from {user_id}: {message}")

            # Send to opponent
            opponent = None
            for player in game['players']:
                if player != user_id:
                    opponent = player
                    break

            if opponent and opponent in self.clients:
                opponent_socket = self.clients[opponent]['socket']
                chat_data = {
                    'type': 'chat',
                    'from': user_id,
                    'message': message
                }
                try:
                    opponent_socket.send(json.dumps(chat_data).encode('utf-8'))
                except:
                    pass

            return {'type': 'chat', 'status': 'sent'}

        elif message_type == 'logout':
            print(f"👋 {user_id} logging out")

            if user_id in self.clients:
                # Handle game cleanup
                game_id = self.clients[user_id].get('game_id')
                if game_id and game_id in self.games:
                    game = self.games[game_id]
                    opponent = None
                    for player in game['players']:
                        if player != user_id:
                            opponent = player
                            break

                    if opponent and opponent in self.clients:
                        try:
                            opponent_socket = self.clients[opponent]['socket']
                            disconnect_data = {
                                'type': 'opponent_disconnected',
                                'game_id': game_id
                            }
                            opponent_socket.send(json.dumps(disconnect_data).encode('utf-8'))
                            # Reset opponent status
                            self.clients[opponent]['status'] = 'online'
                            self.clients[opponent]['game_id'] = None
                        except:
                            pass

                    # remove game
                    del self.games[game_id]

                # Remove client and notify others
                del self.clients[user_id]

                for client_info in self.clients.values():
                    try:
                        client_info['socket'].send(json.dumps({
                            'type': 'user_left',
                            'user_id': user_id
                        }).encode('utf-8'))
                    except:
                        pass

            return {'type': 'logout', 'status': 'success'}

        elif message_type == 'heartbeat':
            # Keep-alive ping from client; respond with ack
            print(f"🔄 Processing: heartbeat from {user_id}")
            return {'type': 'heartbeat_ack'}

        else:
            print(f"❓ Unknown message type: {message_type}")
            return {'type': 'error', 'message': 'Unknown message type'}

    def check_winner(self, board):
        """
        Check a 4x4 board (list length 16) for any 3-in-a-row for X or O.
        Returns 'X' or 'O' if there's a winner, otherwise None.
        """
        size = 4
        win_length = 3

        # defensive: if board length not expected, treat as no winner
        if not isinstance(board, list) or len(board) != size * size:
            return None

        # Convert 1D board to 2D grid
        grid = [board[i * size:(i + 1) * size] for i in range(size)]

        def check_symbol(sym):
            # rows
            for r in range(size):
                for c in range(size - win_length + 1):
                    if all(grid[r][c + i] == sym for i in range(win_length)):
                        return True
            # cols
            for c in range(size):
                for r in range(size - win_length + 1):
                    if all(grid[r + i][c] == sym for i in range(win_length)):
                        return True
            # diag ↘
            for r in range(size - win_length + 1):
                for c in range(size - win_length + 1):
                    if all(grid[r + i][c + i] == sym for i in range(win_length)):
                        return True
            # diag ↙
            for r in range(size - win_length + 1):
                for c in range(win_length - 1, size):
                    if all(grid[r + i][c - i] == sym for i in range(win_length)):
                        return True
            return False

        if check_symbol('X'):
            return 'X'
        if check_symbol('O'):
            return 'O'
        return None

    def stop(self):
        self.running = False
        self.cleanup()

def main():
    print("TicTacToe Server Starting...")
    server = TicTacToeServer(host='0.0.0.0', port=5555)
    try:
        server.start()
    except KeyboardInterrupt:
        print("\n🛑 Received shutdown signal...")
        server.stop()
    except Exception as e:
        print(f"❌ Server error: {e}")
        server.stop()

if __name__ == '__main__':
    main()
