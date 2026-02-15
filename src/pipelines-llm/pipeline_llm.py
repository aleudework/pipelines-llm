from pathlib import Path
import yaml
import logging
from datetime import datetime
import pandas as pd
import lmstudio as lms
from openai import OpenAI

from pipelines_llm.utils.dataframe import load_df, write_df
from pipelines_llm.utils.backup import load_backup, delete_backup, create_backup, check_and_create_backup

class PipelineLLM():

    def __init__(self):
        self.config = None
        self.logging = None
        self.df = None
        self.backup_folder = None
        self.backup_file = None
        self.backup_itr = 100
        self.idx = 0
        self.model_name = None
        self.model = None
        self.url = 'http://127.0.0.1:1234/v1'
        self.prompts = {}

        pass

    def configurate(self, config_path = None, api = False):
        # Sets config
        self.set_config(config_path)

        # Set logging
        self.set_logging()
        msg = "▶ Logging is ready"
        logging.info(msg)
        print(msg)

        # Load df
        self.load_df()
        msg = f"▶ DF loaded, total rows: {len(self.df)}"
        logging.info(msg)
        print(msg)

        # Backup
        self.set_backup_paths()
        self.backup_itr = self.set_backup_itr()

        # Load backup
        df, idx = load_backup(self.backup_file, self.df)
        self.idx = idx
        self.df = df
        msg = f"▶ Data ready, total rows to handle: {len(self.df)}"
        logging.info(msg)
        print(msg)

        # Load model
        self.model_name = self.config['model']
        self.set_model(api = api)
        msg = f"▶ Model loaded: {self.model_name}"
        logging.info(msg)
        print(msg)

        return self.df, self.idx, self.model, self.config, self.backup_itr
    
    def set_prompts(self, prompt_folder = None):
        if prompt_folder is None:
            prompt_folder = Path(__file__).parent / "prompts"
        
        prompts = {}

        for file in prompt_folder.glob("*.txt"):
            key = file.stem  # filnavn uden .txt
            with open(file, "r", encoding="utf-8") as f:
                prompts[key] = f.read()

        self.prompts = prompts
        return self.prompts
    
    def get_prompt(self, prompt_name = None, prompt_data = None, prompt_path = None):
        try:
            if prompt_name:
                prompt = self.prompts.get(prompt_name)
            if prompt_path:
                with open(prompt_path, "r", encoding="utf-8") as f:
                    prompt = f.read()
            
            if prompt_data:
                prompt = prompt.format(**prompt_data)
            
            return prompt
        
        except ValueError as e:
            ValueError("Missing prompt", e)
                

    def load_df(self, df_path = None, exclude_sheets = None):
        if df_path is None:
            df_path = self.config['data']
        else:
            df_path = Path(df_path)

        self.df = load_df(df_path, exclude_sheets)
        return self.df
    
    def write_df(self, df, path = None, index = False):
        if path is None:
            path = self.config['output'] or Path(__file__).parent / "result.parquet"
            
        write_df(df, path, index)

    def set_config(self, config_path = None):
        if config_path is None:
            config_path = Path(__file__).parent / "config.yaml"
        else:
            config_path = Path(config_path)

        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)
            return self.config
    
    def set_logging(self, log_folder = None):
        """
        Sets up a logging handler that logs to a file in the project-specific log folder.
        If the log folder does not exist, it will be created.

        1) Checks if the log folder exists; creates it if necessary.
        2) Sets up a logging handler that writes to a dated log file.
        3) Removes any old logging handlers to avoid duplicate logs.
        """

        # Get log_folder path
        if log_folder is None:
            log_folder = Path(__file__).parent / "logs"
        else:
            log_folder = Path(log_folder)
        
        # Setup log_folder
        log_folder.mkdir(exist_ok=True)

        # Get todays day
        date_str = datetime.now().strftime('%Y-%m-%d')

        # log_file path
        log_file = log_folder / f"log_{date_str}.log"

        # Remove old handlers to prevent duplicate logs
        for handler in logging.root.handlers[:]:
            logging.root.removeHandler(handler)

        # Set up logging to file
        logging.basicConfig(
            filename=log_file,
            filemode='w',  # Overwrite the log file every run
            format='%(asctime)s %(levelname)s: %(message)s',
            datefmt='%H:%M:%S',
            level=logging.INFO
        )

        self.logging = logging
        return self.logging
    
    def set_backup_paths(self, backup_folder = None):
        # Get backup_folder path
        if backup_folder is None:
            backup_folder = Path(__file__).parent / "backup"
        else:
            backup_folder = Path(backup_folder)
        
        # Setup backup_folder
        backup_folder.mkdir(exist_ok=True)

        backup_file = backup_folder / "backup.parquet"

        self.backup_folder = backup_folder
        self.backup_file = backup_file
        return self.backup_folder, self.backup_file
    
    def set_backup_itr(self, backup_itr = 100):
        self.backup_itr = self.config.get('backup_itr') or backup_itr
    
    def set_model(self, model_name = None, api = False, config = None, url = None):
        if model_name is None:
            model_name = self.model_name
        if config is None:
            config = self.config

        # Hvis model_name fortsat er None, så tag fr aconfig
        if model_name is None and config:
            model_name = config['model']

        if url is None:
            url = self.url

        if api:
            self.model = lms.llm(model_name)
        else:
            self.model = OpenAI(
            base_url=self.url,
            api_key="ligegyldigt"
        )
    
    # Backup files
    def delete_backup(self, backup_file = None):
        if backup_file is None:
            backup_file = self.backup_file
        
        delete_backup(backup_file)
        
    def create_backup(self, df = None, idx = None, backup_file = None):
        if df is None:
            df = self.df
        if idx is None:
            idx = self.idx
        if backup_file is None:
            backup_file = self.backup_file

        create_backup(df, idx, backup_file)

            
    def check_and_create_backup(self, df = None, idx = None, backup_file = None, backup_itr = None):
        if df is None:
            df = self.df
        if idx is None:
            idx = self.idx
        if backup_file is None:
            backup_file = self.backup_file
        if backup_itr is None:
            backup_itr = self.backup_itr
        
        check_and_create_backup(df, idx, backup_file, backup_itr)

    def model_response(self, prompt = None, system_prompt = None, model_name = None, reasoning = None, text_format = None, raw_response = False):
        try:
            if model_name is None:
                model_name = self.model_name
            
            model_input = []

            if system_prompt is not None:
                model_input.append({"role": "system", "content": system_prompt})
            
            if prompt is not None:
                model_input.append({"role": "user", "content": prompt})

            params = {
                "model": model_name,
                "input": model_input
            }

            if text_format is not None:
                params["text_format"] = text_format
            if reasoning is not None:
                params["reasoning"] = {"effort": reasoning}

            # Generate response
            response = self.client.responses.parse(**params)

            # Retuner struktureret format
            if raw_response:
                return response
            elif text_format:
                return response.output_parsed
            else:
                return response.output_text
        
        except Exception as e:
            msg = f"Error in model_response {e}"
            logging.error(msg)
            print(msg)

        
