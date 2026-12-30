import json
import os
from pathlib import Path
import re
import tempfile
import subprocess

# 確保state中 password跟condition不會同時出現
# 理論上也不該同時出現
# 同時出現會影響 make_move的判斷
class TPGame:
    def __init__(self, user_id, language="zh"):
        self.user_id = user_id
        self.FilePath = self.progress_path(user_id)
        self.language = language
        resume = self.FilePath.exists()
        source = self.FilePath if resume else Path("saves/states.json")
        with source.open(encoding="utf-8") as f:
            self.states = json.load(f)
        self.current_state_id = self.states[-1]["current_state"]
        if not resume:
            self.state_reach(self.get_current_state())

    @staticmethod
    def progress_path(user_id):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", str(user_id)):
            raise ValueError("Invalid player identifier")
        return Path("saves") / f"states_{user_id}.json"

    @classmethod
    def reset(cls, user_id):
        cls.progress_path(user_id).unlink(missing_ok=True)

    def save(self):
        self.states[-1]["current_state"] = self.current_state_id
        # Replace the previous save only after the new JSON is complete.
        tmp = tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=self.FilePath.parent,
            prefix=".progress-", suffix=".tmp", delete=False,
        )
        try:
            with tmp:
                json.dump(self.states, tmp, ensure_ascii=False)
            os.replace(tmp.name, self.FilePath)
        finally:
            Path(tmp.name).unlink(missing_ok=True)

    def get_current_state(self):
        for state in self.states:
            if state["id"] == self.current_state_id:
                return state
        return None

    def if_condition(self, state_id, conditionKey):
        for state in self.states:
            if state["id"] == state_id:
                condi_state = state
                break
        value = condi_state[conditionKey]
        if isinstance(value, bool):
            return value
        if value == 0: # 因為playerReach是計次的，所以如果不是純的布林值的話，得用數字判斷。
            return False 
        else:
            return True
        
    def state_reach(self, state):
        if "playerReach" in state:
            reach_time = state["playerReach"] + 1
            state["playerReach"] = int(reach_time)

    def get_possible_moves(self):
        state = self.get_current_state()
        if state:
            return state["possibleMoves"][self.language]
        return []
    
    def make_move(self, action):
        state = self.get_current_state()
        if not state:
            return None
        if self.current_state_id == "5_0":
            return "遊戲結束"
        for move in state["possibleMoves"][self.language]:
            if move["action"] != action:
                continue  
            
            if "condition" in move:
                conditionKey = move["condition"]["conditionKey"]
                if conditionKey == 'unlocked':
                    condition = self.if_condition(move["condition"]["state"], conditionKey)
                elif conditionKey == 'playerReach':
                    condition = self.if_condition(move["condition"]["state"], conditionKey)
                self.current_state_id = move["nextStateIfConditionTrue"] if condition else move["nextStateIfConditionFalse"]
            else:
                self.current_state_id = move["nextState"]
            break
        else:
            if "password" not in state:
                return False
            state["playersAttempts"] += 1
            if str(state["password"]) != str(action):
                self.save()
                return False
            state["unlocked"] = True
            self.current_state_id = state["unlockedState"]

        self.state_reach(self.get_current_state())
        self.save()
        return True

    def display_with_image(self):
        from PIL import Image

        state = self.get_current_state()
        image_path = os.path.join("images", state["image"])  
        state_description = state["description"][self.language]

        print(f"\n位置: {state['locate']}")
        print(state_description)
        state_actions = '\n'.join([f"- {move['action']}" for move in state["possibleMoves"][self.language]])
        print(f"\n你可以选择:\n{state_actions}")

        # 检查图像文件是否存在，然后打開它
        if os.path.exists(image_path):
            img = Image.open(image_path)
            img.show() 
        else:
            print(f"⚠️ 找不到图像: {image_path}")

    def tg_display(self):
        state = self.get_current_state()
        image = state["image"]
        description = state["description"][self.language]
        actions = state["possibleMoves"][self.language]
        return image, description, actions

    def display(self):
        state = self.get_current_state()
        image_path = os.path.join("images", state["image"])
        state_description = state["description"][self.language]

        print(f"\n位置: {state['locate'][self.language]}")
        print(state_description)
        state_actions = '\n'.join([f"- {move['action']}" for move in state["possibleMoves"][self.language]])

        # 圖片轉換成ASCII
        if os.path.exists(image_path):
            try:
                command = ["ascii-image-converter", "--width=100", image_path]
                result = subprocess.run(command, capture_output=True, text=True, check=True)
                print(result.stdout)  # 輸出ASCII
            except FileNotFoundError:
                print(f"可另開提示圖片：{image_path}")
            except subprocess.CalledProcessError as e:
                print("⚠️ 轉換失敗：")
                print(e.stderr)
        else:
            print(f"⚠️ 找不到圖片: {image_path}")
        
        print(f"\n你可以选择:\n{state_actions}")


# CLI 版本的遊戲執行函數
def cli_game_loop():
    user_id = "local_player"
    game = TPGame(user_id)

    print("🎮 歡迎來到密室逃脫遊戲！")
    print("輸入動作來進行遊戲，輸入 'exit' 離開，'reset' 重設進度。")
    
    while True:
        game.display()
        action = input("\n請輸入你的動作: ").strip()
        if action.lower() == "exit":
            print("遊戲結束，期待你的下一次挑戰！")
            break
        if action.lower() == "reset":
            TPGame.reset(user_id)
            game = TPGame(user_id)
            continue
        result = game.make_move(action)
        if result == "遊戲結束":
            print("🎉 恭喜你成功逃脫！")
            break
        elif not result:
            print("❌ 密碼錯誤或行動無效，請重試！")

# 判斷是否是主程式
if __name__ == "__main__":
    cli_game_loop()