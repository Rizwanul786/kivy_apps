import socket
import threading
import json
import time
from kivy.app import App
from kivy.uix.gridlayout import GridLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.animation import Animation
from kivy.core.window import Window
from kivy.properties import StringProperty, ListProperty, BooleanProperty
from kivy.clock import Clock
from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleboxlayout import RecycleBoxLayout
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivy.uix.behaviors import FocusBehavior
from kivy.uix.recycleview.layout import LayoutSelectionBehavior
from kivy.metrics import dp
from kivy.factory import Factory
from kivy.lang import Builder
from kivy.core.window import Window
from kivy.uix.widget import Widget
from login import LoginScreen


class UserListItem(RecycleDataViewBehavior, BoxLayout):
    username = StringProperty('')
    status = StringProperty('online')
    
    def refresh_view_attrs(self, rv, index, data):
        self.username = data['username']
        self.status = data['status']
        return super().refresh_view_attrs(rv, index, data)
    
    def on_user_selected(self):
        app = App.get_running_app()
        app.selected_opponent = self.username
        app.invite_user(self.username)


Builder.load_string('''
<CustomLabel>:
    text_size: self.size
    valign: 'middle'
    padding_x: 10
    canvas.before:
        Color:
            rgba: 0.2, 0.2, 0.2, 1
        Rectangle:
            pos: self.pos
            size: self.size
    on_touch_down:
        if self.collide_point(*args[1].pos): app.invite_user(self.text.split(' (')[0])

<UsersRecycleView>:
    viewclass: 'CustomLabel'
    RecycleBoxLayout:
        default_size: None, dp(56)
        default_size_hint: 1, None
        size_hint_y: None
        height: self.minimum_height
        orientation: 'vertical'
''')

class UsersRecycleView(RecycleView):
    def __init__(self, **kwargs):
        super(UsersRecycleView, self).__init__(**kwargs)
        self.data = []
    
    def update_users(self, users):
        # Filter out current user and update the data
        app = App.get_running_app()
        filtered_users = [user for user in users if user['name'] != app.username]
        self.data = [{'text': f"{user['name']} ({user['status']})"} for user in filtered_users]

# Register with Factory
Factory.register('UserListItem', cls=UserListItem)

class CustomLabel(Label):
    pass

class ChatMessage(BoxLayout):
    message = StringProperty('')
    is_own = BooleanProperty(False)


from kivy.metrics import dp
from kivy.uix.scrollview import ScrollView


class LobbyScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.setup_ui()
        
    def setup_ui(self):
        layout = BoxLayout(orientation='vertical', padding=20, spacing=15)
        
        self.title = Label(
            text='Online Players', 
            font_size=28,
            size_hint=(1, 0.1)
        )
        
        # Connection status
        self.status_label = Label(
            text='Status: Connecting...', 
            font_size=16,
            size_hint=(1, 0.05),
            color=(0.8, 0.8, 0.2, 1)
        )
        
        # Users list
        self.users_view = UsersRecycleView()
        self.users_view.size_hint = (1, 0.65)
        
        # Bottom buttons
        button_layout = BoxLayout(size_hint=(1, 0.2), spacing=10)
        refresh_btn = Button(text='Refresh', size_hint=(0.5, 1))
        refresh_btn.bind(on_press=self.refresh_users)
        
        logout_btn = Button(text='Logout', size_hint=(0.5, 1), background_color=(0.8, 0.2, 0.2, 1))
        logout_btn.bind(on_press=self.logout)  # This will pass the button instance
        
        button_layout.add_widget(refresh_btn)
        button_layout.add_widget(logout_btn)
        
        layout.add_widget(self.title)
        layout.add_widget(self.status_label)
        layout.add_widget(self.users_view)
        layout.add_widget(button_layout)
        
        self.add_widget(layout)
    
    def refresh_users(self, instance):
        app = App.get_running_app()
        if app.connected:
            app.get_online_users()
            self.status_label.text = 'Status: Refreshing...'
            # Schedule a status update after 2 seconds
            Clock.schedule_once(self.reset_status, 2)
        else:
            app.show_error_popup("Not connected to server")
    
    def reset_status(self, dt):
        app = App.get_running_app()
        if app.connected:
            self.status_label.text = f'Status: Connected ({len(self.users_view.data)} users online)'
        else:
            self.status_label.text = 'Status: Disconnected'
    
    def logout(self, instance):
        # The 'instance' parameter is the button that was clicked
        app = App.get_running_app()
        app.logout()

class GameScreen(Screen):
    status_text = StringProperty("Your turn")
    chat_messages = ListProperty([])
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.setup_ui()
        
    def setup_ui(self):
        main_layout = BoxLayout(orientation='horizontal', spacing=10, padding=10)
        
        # Game board area
        game_area = BoxLayout(orientation='vertical', size_hint=(0.7, 1))
        
        # Status label
        self.status_label = Label(
            text=self.status_text,
            font_size=24,
            size_hint=(1, 0.1)
        )
        
        self.board = GridLayout(cols=4, spacing=5, size_hint=(1, 0.7))

        # Define the positions to be disabled (e.g., 5, 6, 9, 10 for a center cross)
        self.disabled_positions = {1, 7, 8, 14}
        # import random
        # self.disabled_positions = random.sample(range(16), 4)  # pick 4 out of 16
        # Note: Using a set for faster lookup.

        # Initialize board buttons
        self.buttons = []
        for i in range(16):
            btn = Button(
                text="",
                font_size=40,
                background_normal="",
                background_color=(0.15, 0.6, 0.8, 1),
            )
            # Check if the current button's index should be disabled
            if i in self.disabled_positions:
                btn.disabled = True
                btn.background_color = (0.3, 0.3, 0.3, 1) # A darker gray for disabled buttons
            else:
                btn.bind(on_press=lambda instance, pos=i: self.make_move(pos))
            
            self.buttons.append(btn)
            self.board.add_widget(btn)
        
        # Home button
        home_btn = Button(
            text="Leave Game", 
            size_hint=(1, 0.1),
            background_color=(0.8, 0.4, 0.2, 1),
        )
        home_btn.bind(on_press=self.leave_game)
        
        game_area.add_widget(self.status_label)
        game_area.add_widget(self.board)
        game_area.add_widget(home_btn)
        
        # Chat area
        chat_area = BoxLayout(orientation='vertical', size_hint=(0.3, 1))
        
        chat_title = Label(text='Chat', size_hint=(1, 0.1))
        
        # Chat messages
        self.chat_scroll = ScrollView(size_hint=(1, 0.7))
        self.chat_layout = BoxLayout(orientation='vertical', size_hint_y=None)
        self.chat_layout.bind(minimum_height=self.chat_layout.setter('height'))
        self.chat_scroll.add_widget(self.chat_layout)
        
        # Chat input
        chat_input_layout = BoxLayout(size_hint=(1, 0.2), spacing=5)
        self.chat_input = TextInput(
            hint_text='Type your message...',
            multiline=False,
            size_hint=(0.7, 1)
        )
        # Add Enter key binding for chat input
        self.chat_input.bind(on_text_validate=self.send_chat)
        
        chat_send_btn = Button(text='Send', size_hint=(0.3, 1))
        chat_send_btn.bind(on_press=self.send_chat)
        
        chat_input_layout.add_widget(self.chat_input)
        chat_input_layout.add_widget(chat_send_btn)
        
        chat_area.add_widget(chat_title)
        chat_area.add_widget(self.chat_scroll)
        chat_area.add_widget(chat_input_layout)
        
        main_layout.add_widget(game_area)
        main_layout.add_widget(chat_area)
        
        self.add_widget(main_layout)
        
        self.bind(status_text=self.update_status_label)
        self.bind(chat_messages=self.update_chat_display)
        
    def update_status_label(self, instance, value):
        self.status_label.text = value
        
    def update_chat_display(self, instance, value):
        self.chat_layout.clear_widgets()
        for msg_data in value:
            msg_label = Label(
                text=msg_data['message'],
                text_size=(None, None),
                size_hint_y=None,
                height=40,
                color=(0.2, 0.8, 0.2, 1) if msg_data['is_own'] else (0.8, 0.8, 0.8, 1)
            )
            self.chat_layout.add_widget(msg_label)
        
        # Scroll to bottom
        Clock.schedule_once(self.scroll_to_bottom, 0.1)
    
    def scroll_to_bottom(self, dt):
        self.chat_scroll.scroll_y = 0
        
    def make_move(self, position):
        app = App.get_running_app()
        # Check if it's the player's turn and the position is empty
        if (app.current_player == app.username and 
            app.game_id and 
            self.buttons[position].text == "" and
            app.connected):
            app.send_move(position)
            # Temporarily disable the button to prevent double-clicking
            self.buttons[position].disabled = True
            Clock.schedule_once(lambda dt: setattr(self.buttons[position], 'disabled', False), 1)
        else:
            if app.current_player != app.username:
                app.show_error_popup("It's not your turn!")
            elif not app.connected:
                app.show_error_popup("Not connected to server!")
    
    def leave_game(self, instance):
        app = App.get_running_app()
        app.leave_game()
    
    def send_chat(self, instance):
        app = App.get_running_app()
        message = self.chat_input.text.strip()
        if message and app.game_id and app.connected:
            app.send_chat(message)
            self.chat_input.text = ""
        elif not app.connected:
            app.show_error_popup("Not connected to server!")
    
    def update_board(self, board):
        for i, symbol in enumerate(board):
            self.buttons[i].text = symbol
            # Re-enable all buttons, but keep disabled ones disabled
            if i not in self.disabled_positions:
                self.buttons[i].disabled = False
                self.buttons[i].background_color = (0.15, 0.6, 0.8, 1) if symbol == '' else (
                    (0.9, 0.2, 0.2, 1) if symbol == 'X' else (0.2, 0.8, 0.2, 1)
                )
            
    def add_chat_message(self, message, is_own=False):
        new_messages = list(self.chat_messages)
        new_messages.append({'message': message, 'is_own': is_own})
        if len(new_messages) > 50:  # Limit chat history
            new_messages = new_messages[-50:]
        self.chat_messages = new_messages


class InvitePopup(Popup):
    def __init__(self, opponent, **kwargs):
        super().__init__(**kwargs)
        self.title = f"Invite from {opponent}"
        self.size_hint = (0.8, 0.4)
        self.opponent = opponent
        
        layout = BoxLayout(orientation='vertical', spacing=10, padding=10)
        message = Label(text=f"{opponent} wants to play Tic Tac Toe with you!")
        
        btn_layout = BoxLayout(spacing=10, size_hint=(1, 0.4))
        accept_btn = Button(text='Accept')
        decline_btn = Button(text='Decline', background_color=(0.8, 0.2, 0.2, 1))
        
        accept_btn.bind(on_press=lambda x: self.respond(True))
        decline_btn.bind(on_press=lambda x: self.respond(False))
        
        btn_layout.add_widget(accept_btn)
        btn_layout.add_widget(decline_btn)
        
        layout.add_widget(message)
        layout.add_widget(btn_layout)
        
        self.content = layout
        
    def respond(self, accepted):
        app = App.get_running_app()
        app.respond_to_invite(accepted)
        self.dismiss()


class TicTacToeApp(App):
    def build(self):
        Window.softinput_mode = 'below_target'  # Push content up when keyboard appears
        Window.keyboard_anim_args = {'d': 0.2, 't': 'linear'}  # Smooth keyboard animation
        self.username = ""
        self.server_ip = "localhost"
        self.server_port = 5555
        self.client_socket = None
        self.connected = False
        self.game_id = None
        self.opponent = None
        self.current_player = None
        self.player_symbol = None
        self.selected_opponent = None
        self.invite_popup = None
        self.listen_thread = None
        self.heartbeat_event = None
        self.restart_popup = None
        
        # Set up screens
        self.screen_manager = ScreenManager()
        
        self.login_screen = LoginScreen(name='login')
        self.lobby_screen = LobbyScreen(name='lobby')
        self.game_screen = GameScreen(name='game')
        
        self.screen_manager.add_widget(self.login_screen)
        self.screen_manager.add_widget(self.lobby_screen)
        self.screen_manager.add_widget(self.game_screen)
        
        Window.size = (800, 600)
        Window.minimum_width, Window.minimum_height = 800, 600
        
        return self.screen_manager
    
    def connect_to_server(self, username, server_ip, server_port):
        try:
            print(f"Attempting to connect to {server_ip}:{server_port}...")
            # Create socket connection
            self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.client_socket.settimeout(10)  # 10 second timeout
            self.client_socket.connect((server_ip, server_port))
            
            # Remove timeout after connection
            self.client_socket.settimeout(None)
            
            # Store connection info
            self.username = username
            self.server_ip = server_ip
            self.server_port = server_port
            self.connected = True
            
            print("Connected to server, sending login...")
            
            # Send login message to server
            login_data = {
                'type': 'login',
                'username': username
            }
            self.send_message(login_data)
            print(f"Sent login message: {login_data}")
            
            # Start listening thread
            self.listen_thread = threading.Thread(target=self.listen_to_server, daemon=True)
            self.listen_thread.start()
            print("Listening thread started")
            
            # Start heartbeat
            self.start_heartbeat()
            
        except ConnectionRefusedError:
            print("Connection refused")
            self.show_error_popup("Connection refused. Make sure the server is running.")
            self.connected = False
        except socket.timeout:
            print("Connection timeout")
            self.show_error_popup("Connection timeout. Check server address and port.")
            self.connected = False
        except Exception as e:
            print(f"Connection error: {e}")
            self.show_error_popup(f"Connection error: {str(e)}")
            self.connected = False
    
    def send_message(self, data):
        """Send a message to the server with proper error handling"""
        if not self.connected or not self.client_socket:
            return False
            
        try:
            message = json.dumps(data)
            self.client_socket.send(message.encode('utf-8'))
            return True
        except Exception as e:
            print(f"Failed to send message: {e}")
            self.handle_connection_error()
            return False
    
    def start_heartbeat(self):
        """Send periodic heartbeat to keep connection alive"""
        def send_heartbeat(dt):
            if self.connected:
                heartbeat = {'type': 'heartbeat', 'user_id': self.username}
                if not self.send_message(heartbeat):
                    self.handle_connection_error()
        
        # Send heartbeat every 30 seconds
        self.heartbeat_event = Clock.schedule_interval(send_heartbeat, 30)
    
    def stop_heartbeat(self):
        """Stop the heartbeat timer"""
        if self.heartbeat_event:
            self.heartbeat_event.cancel()
            self.heartbeat_event = None
    
    def handle_connection_error(self):
        """Handle connection errors and cleanup"""
        print("Handling connection error...")
        self.connected = False
        self.stop_heartbeat()
        
        if self.client_socket:
            try:
                self.client_socket.close()
            except:
                pass
            self.client_socket = None
        
        # Update UI on main thread
        Clock.schedule_once(lambda dt: self.show_error_popup("Connection to server lost"), 0)
        Clock.schedule_once(lambda dt: self.switch_screen('login'), 1)
    
    def listen_to_server(self):
        print("Starting to listen to server...")
        buffer = ""
        
        while self.connected:
            try:
                # Use a smaller receive size and build complete messages
                data = self.client_socket.recv(1024).decode('utf-8')
                if not data:
                    print("Server disconnected (no data)")
                    break
                
                buffer += data
                
                # Process complete JSON messages
                while '\n' in buffer or buffer.strip():
                    if '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                    else:
                        line = buffer.strip()
                        buffer = ""
                    
                    if line.strip():
                        try:
                            message_data = json.loads(line.strip())
                            print(f"Received from server: {message_data}")
                            Clock.schedule_once(lambda dt, data=message_data: self.handle_server_message(data), 0)
                        except json.JSONDecodeError as e:
                            print(f"Invalid JSON received: {line.strip()}, error: {e}")
                            continue
                
            except socket.error as e:
                print(f"Socket error in listen thread: {e}")
                break
            except Exception as e:
                print(f"Error in listen thread: {e}")
                break
        
        print("Listen thread ending...")
        if self.connected:
            self.handle_connection_error()
    
    def handle_server_message(self, data):
        print(f"Handling message: {data}")
        message_type = data.get('type')
        
        if message_type == 'login':
            if data.get('status') == 'success':
                self.connected = True
                self.username = data.get('user_id', self.username)
                print(f"Login successful, username: {self.username}")
                self.switch_screen('lobby')
                self.lobby_screen.title.text = f'Online Players - Logged in as: {self.username}'
                self.lobby_screen.status_label.text = 'Status: Connected'
                self.get_online_users()
            else:
                error_msg = data.get('message', 'Login failed')
                print(f"Login failed: {error_msg}")
                self.show_error_popup(error_msg)
                self.connected = False
                
        elif message_type == 'user_list':
            print(f"Received user list: {data['users']}")
            self.lobby_screen.users_view.update_users(data['users'])
            self.lobby_screen.status_label.text = f'Status: Connected ({len(data["users"])} users online)'
            
        elif message_type == 'invite':
            from_user = data.get('from')
            game_id = data.get('game_id')
            self.selected_opponent = from_user
            self.game_id = game_id
            print(f"Received invite from {from_user}")
            self.show_invite_popup(from_user)
            
        elif message_type == 'invite_response':
            if data.get('status') == 'declined':
                self.show_error_popup("Invitation declined")
            elif data.get('status') == 'accepted':
                print("Invitation accepted, waiting for game start...")
                
        elif message_type == 'game_start':
            self.game_id = data.get('game_id')
            players = data.get('players', [])
            if len(players) >= 2:
                self.opponent = players[1] if players[0] == self.username else players[0]
                self.player_symbol = data.get('your_symbol')
                self.current_player = players[0]  # First player starts
                
                print(f"Game started: ID={self.game_id}, Opponent={self.opponent}, Symbol={self.player_symbol}")
                
                self.switch_screen('game')
                status_text = "Your turn" if self.current_player == self.username else f"{self.opponent}'s turn"
                self.game_screen.status_text = status_text
                
                # Clear the board for new game
                self.game_screen.update_board([''] * 16)
                # Initialize empty chat with placeholder
                self.game_screen.chat_messages = []
                
        elif message_type == 'move_made':
            position = data.get('position')
            symbol = data.get('symbol')
            self.current_player = data.get('current_player')
            board = data.get('board', [''] * 9)
            
            print(f"Move made: pos={position}, symbol={symbol}, next_player={self.current_player}")
            
            self.game_screen.update_board(board)
            
            game_status = data.get('game_status')
            if game_status == 'finished':
                winner = data.get('winner')
                if winner == self.player_symbol:
                    self.game_screen.status_text = "🎉 You win!"
                elif winner == 'draw':
                    self.game_screen.status_text = "😐 It's a draw!"
                else:
                    self.game_screen.status_text = f"😞 {self.opponent} wins!"
            elif game_status == 'draw':
                self.game_screen.status_text = "😐 It's a draw!"
            else:
                status_text = "Your turn" if self.current_player == self.username else f"{self.opponent}'s turn"
                self.game_screen.status_text = status_text
                
        elif message_type == 'chat':
            from_user = data.get('from')
            message = data.get('message')
            if from_user != self.username:  # Don't show own messages twice
                self.game_screen.add_chat_message(f"{from_user}: {message}")
            
        elif message_type == 'user_left':
            print(f"User left: {data.get('user_id')}")
            # Update user list if we're in lobby
            if self.screen_manager.current == 'lobby':
                self.get_online_users()
            
        elif message_type == 'user_joined':
            print(f"User joined: {data.get('user_id')}")
            # Update user list if we're in lobby
            if self.screen_manager.current == 'lobby':
                self.get_online_users()
            
        elif message_type == 'opponent_disconnected':
            self.game_screen.status_text = "Opponent disconnected"
            self.show_error_popup("Your opponent disconnected")
            Clock.schedule_once(lambda dt: self.leave_game(), 2)
            
        elif message_type == 'heartbeat_response':
            # Server responded to heartbeat, connection is alive
            pass
    
    def switch_screen(self, screen_name):
        self.screen_manager.current = screen_name
    
    def get_online_users(self):
        if self.connected and self.client_socket:
            message = {'type': 'get_users', 'user_id': self.username}
            if self.send_message(message):
                print("Requested user list")
            else:
                self.show_error_popup("Failed to get user list")
    
    def invite_user(self, username):
        if not self.connected:
            self.show_error_popup("Not connected to server")
            return
            
        if username == self.username:
            self.show_error_popup("Cannot invite yourself")
            return
            
        message = {
            'type': 'invite',
            'user_id': self.username,
            'opponent': username
        }
        if self.send_message(message):
            print(f"Sent invite to {username}")
        else:
            self.show_error_popup("Failed to send invitation")
    
    def respond_to_invite(self, accepted):
        if not self.connected or not self.selected_opponent:
            return
            
        message = {
            'type': 'invite_response',
            'user_id': self.username,
            'opponent': self.selected_opponent,
            'game_id': self.game_id,
            'accepted': accepted
        }
        if self.send_message(message):
            print(f"Responded to invite: {accepted}")
        else:
            self.show_error_popup("Failed to respond to invitation")
    
    def send_move(self, position):
        if not self.connected or not self.game_id:
            return
            
        message = {
            'type': 'move',
            'user_id': self.username,
            'game_id': self.game_id,
            'position': position
        }
        if self.send_message(message):
            print(f"Sent move: position {position}")
        else:
            self.show_error_popup("Failed to send move")
    
    def send_chat(self, message):
        if not self.connected or not self.game_id:
            return
            
        chat_data = {
            'type': 'chat',
            'user_id': self.username,
            'game_id': self.game_id,
            'message': message
        }
        if self.send_message(chat_data):
            self.game_screen.add_chat_message(f"You: {message}", is_own=True)
            print(f"Sent chat: {message}")
        else:
            self.show_error_popup("Failed to send message")
    
    def leave_game(self):
        if self.connected and self.game_id:
            leave_message = {
                'type': 'leave_game',
                'user_id': self.username,
                'game_id': self.game_id
            }
            self.send_message(leave_message)
        
        self.game_id = None
        self.opponent = None
        self.current_player = None
        self.player_symbol = None
        self.switch_screen('lobby')
        self.game_screen.update_board([''] * 9)
        self.game_screen.chat_messages = []
        self.game_screen.status_text = "Your turn"
        
        # Refresh user list when returning to lobby
        if self.connected:
            self.get_online_users()
    
    def logout(self):
        print("Logout calling f1==>>>>")
        # Stop heartbeat first
        self.stop_heartbeat()
        
        if self.connected and self.client_socket:
            message = {
                'type': 'logout',
                'user_id': self.username
            }
            try:
                self.send_message(message)
                print("Sent logout message")
                time.sleep(0.1)  # Give server time to process logout
            except:
                pass
            
            try:
                self.client_socket.close()
            except:
                pass
        
        self.connected = False
        self.username = ""
        self.client_socket = None
        self.game_id = None
        self.opponent = None
        self.current_player = None
        self.player_symbol = None
        self.selected_opponent = None
        
        # Close any open popups
        if self.invite_popup:
            self.invite_popup.dismiss()
            self.invite_popup = None
            
        # Handle restart_popup if it exists
        if hasattr(self, 'restart_popup') and self.restart_popup:
            self.restart_popup.dismiss()
            self.restart_popup = None
        
        self.switch_screen('login')
        
        # Clear login form
        self.login_screen.username_input.text = ""
    def show_invite_popup(self, opponent):
        # Close existing popup if any
        if self.invite_popup:
            self.invite_popup.dismiss()
        
        self.invite_popup = InvitePopup(opponent=opponent)
        self.invite_popup.open()
        
    def show_error_popup(self, message):
        layout = BoxLayout(orientation='vertical', spacing=10, padding=10)
        label = Label(text=message, text_size=(None, None))
        ok_btn = Button(text='OK', size_hint=(1, 0.4))
        
        layout.add_widget(label)
        layout.add_widget(ok_btn)
        
        popup = Popup(title='Error', content=layout, size_hint=(0.7, 0.4))
        ok_btn.bind(on_press=popup.dismiss)
        popup.open()
        
    def on_stop(self):
        """Called when the app is closing"""
        print("App is closing, cleaning up...")
        self.logout()


if __name__ == '__main__':
    # Start the client
    print("Starting TicTacToe Client...")
    TicTacToeApp().run()