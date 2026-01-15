import os
import requests
from typing import List, Dict, Any
from github import Github, Repository, Auth
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
import json

load_dotenv()

class AdvancedGitHubAnalyzer:
    def __init__(self):
        # OpenRouter настройки
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        if not self.api_key:
            print("❌ ОШИБКА: OPENROUTER_API_KEY не установлен в .env файле!")
            print("Получи ключ на: https://openrouter.ai/keys")
            exit(1)
        
        self.api_url = "https://openrouter.ai/api/v1/chat/completions"
        #self.model = "qwen/qwen-2.5-vl-7b-instruct:free"
        self.model = "deepseek/deepseek-r1-0528:free"

        # GitHub клиент
        github_token = os.getenv("GITHUB_TOKEN")
        if not github_token:
            print("❌ ОШИБКА: GITHUB_TOKEN не установлен в .env файле!")
            print("Получи токен на: https://github.com/settings/tokens")
            exit(1)
        
        auth = Auth.Token(github_token)
        self.github = Github(auth=auth)
        self.repo_cache = {}
        
        # Список доменов крупных корпораций
        self.corporate_domains = {
            'google.com': 'Google', 'microsoft.com': 'Microsoft',
            'apple.com': 'Apple', 'amazon.com': 'Amazon',
            'facebook.com': 'Facebook', 'meta.com': 'Meta',
            'github.com': 'GitHub', 'ibm.com': 'IBM',
            'intel.com': 'Intel', 'oracle.com': 'Oracle',
            'salesforce.com': 'Salesforce', 'adobe.com': 'Adobe',
        }
        
        # Ключевые слова для security issues
        self.security_keywords = [
            'security', 'vulnerability', 'vuln', 'cve', 'xss', 'csrf', 'sqli',
            'buffer overflow', 'race condition', 'privilege escalation', 'dos',
            'authentication bypass', 'authorization', 'insecure', 'exploit',
            'critical', 'high severity', 'severity: critical', 'severity: high',
            'security fix', 'security patch', 'security advisory', 'malicious',
            'injection', 'overflow', 'bypass', 'backdoor', 'phishing', 'malware'
        ]
    
    """ def _call_openrouter(self, messages: List[Dict]) -> str:
        ""Вызов OpenRouter API""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com",
            "X-Title": "GitHub Analyzer"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 2000,
        }
        
        try:
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                return result["choices"][0]["message"]["content"]
            else:
                error_msg = f"Ошибка API ({response.status_code}): "
                try:
                    error_data = response.json()
                    if "error" in error_data:
                        error_msg += error_data["error"].get("message", str(error_data))
                    else:
                        error_msg += response.text[:200]
                except:
                    error_msg += response.text[:200]
                
                return f"❌ {error_msg}"
                
        except requests.exceptions.Timeout:
            return "❌ Таймаут при запросе к OpenRouter"
        except Exception as e:
            return f"❌ Ошибка подключения: {str(e)}"
     """
    def _call_openrouter(self, messages: List[Dict]) -> str:
        """Вызов OpenRouter API"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com",
            "X-Title": "GitHub Analyzer"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 2000,
        }
        
        try:
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            
            # Проверяем статус ответа
            if response.status_code != 200:
                error_msg = f"Ошибка API ({response.status_code}): "
                try:
                    error_data = response.json()
                    error_msg += str(error_data)
                except:
                    error_msg += response.text[:200]
                return f"❌ {error_msg}"
            
            # Парсим ответ
            result = response.json()
            
            # Проверяем структуру ответа
            if "choices" not in result:
                return f"❌ Неожиданный формат ответа от OpenRouter: {result}"
            
            if not result["choices"]:
                return "❌ Пустой ответ от модели"
            
            if "message" not in result["choices"][0]:
                return f"❌ Отсутствует поле 'message' в ответе: {result}"
            
            if "content" not in result["choices"][0]["message"]:
                return f"❌ Отсутствует поле 'content' в ответе: {result}"
            
            return result["choices"][0]["message"]["content"]
            
        except requests.exceptions.Timeout:
            return "❌ Таймаут при запросе к OpenRouter"
        except requests.exceptions.RequestException as e:
            return f"❌ Ошибка сети: {str(e)}"
        except json.JSONDecodeError as e:
            return f"❌ Ошибка парсинга JSON: {str(e)}"
        except Exception as e:
            return f"❌ Неожиданная ошибка: {str(e)}"
    def _is_bot_commit(self, commit) -> bool:
        """Определяем, является ли коммит сделанным ботом"""
        if not hasattr(commit, 'author') or not commit.author:
            return True
        
        author_name = commit.author.name or ""
        author_email = getattr(commit.author, 'email', "") or ""
        author_login = getattr(commit.author, 'login', "") or ""
        
        bot_indicators = [
            'bot', 'dependabot', 'github-actions', 'renovate', 'snyk',
            'greenkeeper', 'whitesource', 'mergify', 'bors', 'pullrequest',
            'ci', 'cd', 'action', 'auto', '[bot]', '(bot)', 'circleci',
            'travis', 'jenkins', 'semantic-release'
        ]
        
        check_strings = [author_name.lower(), author_email.lower(), author_login.lower()]
        
        for check_str in check_strings:
            for indicator in bot_indicators:
                if indicator in check_str:
                    return True
        
        return False
    
    def _extract_corporate_contributors(self, repo: Repository.Repository) -> List[Dict]:
        """Извлекаем контрибьюторов из крупных компаний"""
        corporate_contributors = []
        
        try:
            contributors = repo.get_contributors()[:30]
            
            for contributor in contributors:
                try:
                    user = self.github.get_user(contributor.login)
                    
                    if user.company:
                        company_lower = user.company.lower()
                        for domain, company_name in self.corporate_domains.items():
                            if domain.replace('.com', '').lower() in company_lower:
                                corporate_contributors.append({
                                    'login': user.login,
                                    'name': user.name,
                                    'company': user.company,
                                    'identified_as': company_name,
                                    'contributions': contributor.contributions,
                                    'profile_url': user.html_url
                                })
                                break
                    
                    if user.email:
                        email_domain = user.email.split('@')[-1].lower()
                        if email_domain in self.corporate_domains:
                            corporate_contributors.append({
                                'login': user.login,
                                'name': user.name,
                                'email': user.email,
                                'company': self.corporate_domains[email_domain],
                                'contributions': contributor.contributions,
                                'profile_url': user.html_url
                            })
                            
                except Exception:
                    continue
        
        except Exception as e:
            print(f"⚠️ Ошибка при получении контрибьюторов: {e}")
        
        return corporate_contributors
    
    def _is_pull_request(self, issue) -> bool:
        """Проверяем, является ли issue pull request'ом"""
        # В PyGitHub у pull request'ов есть атрибут pull_request
        return hasattr(issue, 'pull_request') and issue.pull_request is not None
    
    def _format_security_issues_list(self, repo_full_name: str, security_issues: List[Dict]) -> str:
        """Форматирование списка security issues с ссылками"""
        if not security_issues:
            return "❌ Security issues не найдены"
        
        lines = []
        for issue in security_issues[:7]:
            issue_number = issue.get('number', 'N/A')
            issue_title = issue.get('title', 'Без названия')
            issue_state = issue.get('state', 'unknown')
            
            # Правильное определение состояния
            if issue_state == 'open':
                state_icon = "🔴"
                state_text = "ОТКРЫТО"
            elif issue_state == 'closed':
                state_icon = "🟢"
                state_text = "ЗАКРЫТО"
            else:
                state_icon = "⚪"
                state_text = issue_state.upper()
            
            created_at = issue.get('created_at', 'Неизвестно')
            closed_at = issue.get('closed_at', None)
            
            issue_url = f"https://github.com/{repo_full_name}/issues/{issue_number}"
            
            lines.append(f"  - **#{issue_number}** [{issue_title}]({issue_url})")
            lines.append(f"    {state_icon} {state_text} | Создано: {created_at}")
            
            if closed_at and issue_state == 'closed':
                lines.append(f"    📅 Закрыто: {closed_at}")
            
            keyword = issue.get('primary_keyword', issue.get('security_keyword', 'security'))
            lines.append(f"    🔍 Обнаружено по ключевому слову: '{keyword}'")
            lines.append("")
        
        return "\n".join(lines)
    
    def _analyze_issues_advanced(self, repo: Repository.Repository) -> Dict[str, Any]:
        """Расширенный анализ issues с фильтрацией PR и корректным определением состояния"""
        try:
            # Получаем issues (включая pull requests)
            all_items = list(repo.get_issues(state='all')[:150])
            
            # Фильтруем, оставляем только issues (не PR)
            issues = [item for item in all_items if not self._is_pull_request(item)]
            
            if not issues:
                return {
                    'total': 0,
                    'open': 0,
                    'closed': 0,
                    'last_open_date': None,
                    'oldest_open_date': None,
                    'last_closed_date': None,
                    'security_issues_count': 0,
                    'security_issues': []
                }
            
            # Статистика
            total_issues = len(issues)
            open_issues = len([i for i in issues if i.state == 'open'])
            closed_issues = len([i for i in issues if i.state == 'closed'])
            
            # Даты открытых issues
            open_issues_list = [i for i in issues if i.state == 'open']
            
            last_open_date_str = None
            oldest_open_date_str = None
            
            if open_issues_list:
                open_issues_sorted = sorted(open_issues_list, key=lambda x: x.created_at)
                oldest_open_date = open_issues_sorted[0].created_at
                last_open_date = open_issues_sorted[-1].created_at
                
                last_open_date_str = last_open_date.strftime("%Y-%m-%d") if last_open_date else None
                oldest_open_date_str = oldest_open_date.strftime("%Y-%m-%d") if oldest_open_date else None
            
            # Дата последнего закрытого issue
            closed_issues_list = [i for i in issues if i.state == 'closed']
            last_closed_date_str = None
            
            if closed_issues_list:
                closed_issues_with_date = []
                for issue in closed_issues_list:
                    closed_date = issue.closed_at or issue.updated_at
                    if closed_date:
                        closed_issues_with_date.append((issue, closed_date))
                
                if closed_issues_with_date:
                    last_closed = sorted(closed_issues_with_date, key=lambda x: x[1])[-1][0]
                    closed_date = last_closed.closed_at or last_closed.updated_at
                    last_closed_date_str = closed_date.strftime("%Y-%m-%d") if closed_date else None
            
            # Поиск security issues (только среди issues, не PR)
            security_issues = []
            for issue in issues:
                # Пропускаем pull requests
                if self._is_pull_request(issue):
                    continue
                
                text_to_check = f"{issue.title.lower()} {issue.body.lower() if issue.body else ''}"
                
                found_keywords = []
                for keyword in self.security_keywords:
                    if keyword.lower() in text_to_check:
                        found_keywords.append(keyword)
                
                if found_keywords:
                    issue_details = {
                        'number': issue.number,
                        'title': issue.title,
                        'state': issue.state,
                        'created_at': issue.created_at.strftime("%Y-%m-%d") if issue.created_at else None,
                        'closed_at': issue.closed_at.strftime("%Y-%m-%d") if issue.closed_at else None,
                        'updated_at': issue.updated_at.strftime("%Y-%m-%d") if issue.updated_at else None,
                        'security_keywords': found_keywords,
                        'primary_keyword': found_keywords[0],
                        'comments_count': issue.comments,
                        'url': issue.html_url,
                        'is_pull_request': False  # Это точно issue
                    }
                    
                    if hasattr(issue, 'labels'):
                        security_labels = []
                        for label in issue.labels:
                            label_name = label.name.lower()
                            if any(sec_word in label_name for sec_word in ['security', 'vulnerability', 'bug', 'critical']):
                                security_labels.append(label.name)
                        if security_labels:
                            issue_details['security_labels'] = security_labels
                    
                    security_issues.append(issue_details)
            
            return {
                'total': total_issues,
                'open': open_issues,
                'closed': closed_issues,
                'last_open_date': last_open_date_str,
                'oldest_open_date': oldest_open_date_str,
                'last_closed_date': last_closed_date_str,
                'security_issues_count': len(security_issues),
                'security_issues': security_issues[:10]
            }
            
        except Exception as e:
            print(f"⚠️ Ошибка анализа issues: {e}")
            return {
                'total': 0,
                'open': 0,
                'closed': 0,
                'last_open_date': None,
                'oldest_open_date': None,
                'last_closed_date': None,
                'security_issues_count': 0,
                'security_issues': []
            }
    
    def _analyze_activity(self, repo: Repository.Repository) -> Dict[str, Any]:
        """Анализ активности проекта"""
        try:
            commits = list(repo.get_commits()[:50])
            
            if not commits:
                return {
                    'last_update': None,
                    'last_human_update': None,
                    'recent_activity': 0,
                    'human_activity_30d': 0,
                    'total_activity_30d': 0
                }
            
            utc = timezone.utc
            last_update = commits[0].commit.author.date
            
            if last_update and last_update.tzinfo is None:
                last_update = last_update.replace(tzinfo=utc)
            
            last_human_commit_date = None
            for commit in commits:
                if not self._is_bot_commit(commit.commit):
                    last_human_commit_date = commit.commit.author.date
                    if last_human_commit_date and last_human_commit_date.tzinfo is None:
                        last_human_commit_date = last_human_commit_date.replace(tzinfo=utc)
                    break
            
            thirty_days_ago = datetime.now(utc) - timedelta(days=30)
            
            human_commits_30d = 0
            total_commits_30d = 0
            
            for commit in commits:
                commit_date = commit.commit.author.date
                
                if commit_date.tzinfo is None:
                    commit_date = commit_date.replace(tzinfo=utc)
                else:
                    commit_date = commit_date.astimezone(utc)
                
                if commit_date > thirty_days_ago:
                    total_commits_30d += 1
                    if not self._is_bot_commit(commit.commit):
                        human_commits_30d += 1
            
            return {
                'last_update': last_update.strftime("%Y-%m-%d") if last_update else None,
                'last_human_update': last_human_commit_date.strftime("%Y-%m-%d") if last_human_commit_date else None,
                'recent_activity': len(commits),
                'human_activity_30d': human_commits_30d,
                'total_activity_30d': total_commits_30d,
                'bot_activity_ratio': round((total_commits_30d - human_commits_30d) / max(total_commits_30d, 1) * 100, 1)
            }
            
        except Exception as e:
            print(f"⚠️ Ошибка анализа активности: {e}")
            return {
                'last_update': None,
                'last_human_update': None,
                'recent_activity': 0,
                'human_activity_30d': 0,
                'total_activity_30d': 0,
                'bot_activity_ratio': 0
            }
    
    def analyze_repository(self, repo_url: str) -> Dict[str, Any]:
        """Основной анализ репозитория"""
        try:
            repo = self.github.get_repo(repo_url)
            
            basic_info = {
                'full_name': repo.full_name,
                'description': repo.description,
                'language': repo.language,
                'stars': repo.stargazers_count,
                'forks': repo.forks_count,
                'watchers': repo.watchers_count,
                'license': repo.license.name if repo.license else None,
                'created_at': repo.created_at.strftime("%Y-%m-%d") if repo.created_at else None,
                'updated_at': repo.updated_at.strftime("%Y-%m-%d") if repo.updated_at else None,
                'topics': repo.get_topics()[:10],
                'has_wiki': repo.has_wiki,
                'has_projects': repo.has_projects,
                'has_discussions': repo.has_discussions,
                'url': repo.html_url
            }
            
            try:
                readme = repo.get_readme()
                basic_info['readme'] = readme.decoded_content.decode()[:5000]
            except:
                basic_info['readme'] = "README не найден"
            
            activity_info = self._analyze_activity(repo)
            issues_info = self._analyze_issues_advanced(repo)
            corporate_contributors = self._extract_corporate_contributors(repo)
            
            full_report = {
                'basic': basic_info,
                'activity': activity_info,
                'issues': issues_info,
                'corporate_contributors': corporate_contributors,
                'analysis_timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
            self.repo_cache[repo_url] = full_report
            return full_report
            
        except Exception as e:
            return {"error": f"Ошибка анализа: {str(e)}"}
    
    def _format_corporate_contributors(self, contributors: List[Dict]) -> str:
        """Форматирование списка корпоративных контрибьюторов"""
        if not contributors:
            return "Нет контрибьюторов из известных крупных корпораций"
        
        lines = ["**Контрибьюторы из крупных компаний:**"]
        for i, contributor in enumerate(contributors[:8], 1):
            company = contributor.get('company', 'Unknown')
            identified_as = contributor.get('identified_as', company)
            contributions = contributor.get('contributions', 0)
            name = contributor.get('name', contributor['login'])
            profile_url = contributor.get('profile_url', f"https://github.com/{contributor['login']}")
            
            lines.append(
                f"{i}. [{name}]({profile_url}) - {company}"
                f" ({identified_as}) - {contributions} contributions"
            )
        
        return "\n".join(lines)
    
    def generate_summary(self, repo_url: str) -> str:
        """Генерация сводки на основе анализа"""
        if repo_url in self.repo_cache:
            data = self.repo_cache[repo_url]
        else:
            data = self.analyze_repository(repo_url)
        
        if "error" in data:
            return f"❌ Ошибка: {data['error']}"
        
        # Обновленный системный промпт с уточнением про PR
        system_prompt = """Ты - эксперт по анализу GitHub репозиториев. 
Проанализируй предоставленные данные и дай структурированную сводку на русском языке.

ВАЖНО: В анализе используются только ISSUES (вопросы, баги), pull requests исключены из статистики.

Формат ответа:
1. **Предназначение проекта** - что делает проект, его основная функция
2. **Основные метрики** - популярность (звёзды, форки), активность
3. **Активность разработки** - когда последний раз обновлялся, активность людей vs ботов
4. **Состояние поддержки** - анализ issues (открытые/закрытые, security issues)
5. **Контрибьюторы** - наличие поддержки от крупных компаний
6. **Вывод и рекомендации** - общая оценка проекта

Обрати внимание:
- Pull requests исключены из статистики issues
- Security issues могут быть как открытыми, так и закрытыми
- Важно оценить не только количество, но и качество поддержки

Используй markdown. Будь объективным и информативным."""

        security_issues_text = ""
        if data['issues']['security_issues_count'] > 0:
            security_issues_text = f"""
### 🔐 Security Issues (найдено {data['issues']['security_issues_count']}):

{self._format_security_issues_list(data['basic']['full_name'], data['issues']['security_issues'])}

**Примечание:** Pull requests исключены из анализа. Отображаются только security issues.
"""

        user_prompt = f"""
## 📊 ДАННЫЕ ДЛЯ АНАЛИЗА РЕПОЗИТОРИЯ

### Основная информация:
- **Репозиторий**: [{data['basic']['full_name']}]({data['basic']['url']})
- **Описание**: {data['basic']['description'] or 'Нет описания'}
- **Язык программирования**: {data['basic']['language'] or 'Не указан'}
- **Лицензия**: {data['basic']['license'] or 'Не указана'}
- **Создан**: {data['basic']['created_at']}
- **Темы/теги**: {', '.join(data['basic']['topics']) if data['basic']['topics'] else 'Нет'}

### Метрики популярности:
- ⭐ **Звёзд**: {data['basic']['stars']:,}
- 🍴 **Форков**: {data['basic']['forks']:,}
- 👁️ **Watchers**: {data['basic']['watchers']:,}

### Активность разработки:
- 📅 **Последнее обновление**: {data['activity']['last_update'] or 'Нет данных'}
- 👤 **Последнее обновление человеком**: {data['activity']['last_human_update'] or 'Нет данных'}
- 🔄 **Активность за 30 дней**: {data['activity']['human_activity_30d']} коммитов от людей ({data['activity']['total_activity_30d']} всего)
- 🤖 **Доля активности ботов**: {data['activity']['bot_activity_ratio']}%

### Issues аналитика (PULL REQUESTS ИСКЛЮЧЕНЫ):
- 📝 **Всего issues**: {data['issues']['total']:,} (без PR)
- 🔴 **Открыто issues**: {data['issues']['open']:,}
- 🟢 **Закрыто issues**: {data['issues']['closed']:,}
- 📅 **Последний открытый issue**: {data['issues']['last_open_date'] or 'Нет'}
- ⏳ **Самый старый незакрытый issue**: {data['issues']['oldest_open_date'] or 'Нет'}
- 📅 **Последний закрытый issue**: {data['issues']['last_closed_date'] or 'Нет'}

{security_issues_text}

### Контрибьюторы:
{self._format_corporate_contributors(data['corporate_contributors'])}

### Краткое содержание README:
{data['basic']['readme'][:1500]}...

---

Проанализируй эти данные и предоставь подробную сводку на русском языке.
Учитывай, что pull requests исключены из статистики issues.
Security issues могут быть как открытыми, так и закрытыми - учти это в анализе.
"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        response = self._call_openrouter(messages)
        return response
    
    def get_detailed_report(self, repo_url: str) -> Dict[str, Any]:
        """Получение детального отчета (сырые данные)"""
        if repo_url in self.repo_cache:
            return self.repo_cache[repo_url]
        else:
            return self.analyze_repository(repo_url)
    
    def print_security_issues_details(self, repo_url: str):
        """Детальный вывод security issues с состояниями"""
        data = self.get_detailed_report(repo_url)
        
        if "error" in data:
            print(f"❌ Ошибка: {data['error']}")
            return
        
        if data['issues']['security_issues_count'] == 0:
            print("✅ Security issues не найдены")
            return
        
        print(f"\n🔐 ДЕТАЛЬНАЯ ИНФОРМАЦИЯ О SECURITY ISSUES:")
        print("=" * 70)
        
        open_security = 0
        closed_security = 0
        
        for i, issue in enumerate(data['issues']['security_issues'], 1):
            if issue['state'] == 'open':
                open_security += 1
                state_display = "🔴 ОТКРЫТО"
            else:
                closed_security += 1
                state_display = "🟢 ЗАКРЫТО"
            
            print(f"\n{i}. #{issue['number']}: {issue['title']}")
            print(f"   {state_display}")
            print(f"   📅 Создано: {issue.get('created_at', 'N/A')}")
            
            if issue['state'] == 'closed' and issue.get('closed_at'):
                print(f"   📅 Закрыто: {issue['closed_at']}")
            
            print(f"   🔗 Ссылка: {issue.get('url', 'N/A')}")
            
            keywords = issue.get('security_keywords', [])
            if keywords:
                print(f"   🔍 Ключевые слова: {', '.join(keywords[:3])}")
            
            if issue.get('security_labels'):
                print(f"   🏷️  Лейблы: {', '.join(issue['security_labels'])}")
            
            print(f"   💬 Комментариев: {issue.get('comments_count', 0)}")
        
        print("\n" + "=" * 70)
        print(f"📊 СТАТИСТИКА SECURITY ISSUES:")
        print(f"   Всего: {data['issues']['security_issues_count']}")
        print(f"   🔴 Открыто: {open_security}")
        print(f"   🟢 Закрыто: {closed_security}")
        
        if open_security > 0:
            print(f"   ⚠️  ВНИМАНИЕ: Есть {open_security} открытых security issues!")

def main():
    analyzer = AdvancedGitHubAnalyzer()
    
    print("🔍 GitHub Advanced Analyzer v3.0")
    print("=" * 70)
    print("✓ Исключает pull requests из статистики issues")
    print("✓ Корректно определяет состояния security issues")
    print("✓ Показывает детальную информацию о security issues")
    print("=" * 70)
    
    while True:
        try:
            print("\n" + "-" * 40)
            repo_input = input("Введите репозиторий (owner/repo) или 'exit': ").strip()
            
            if repo_input.lower() in ['exit', 'quit', 'выход']:
                print("\n👋 До свидания!")
                break
            
            if not repo_input or '/' not in repo_input:
                print("❌ Неверный формат. Используйте: owner/repo")
                continue
            
            print(f"\n🔄 Анализирую {repo_input}...")
            
            try:
                summary = analyzer.generate_summary(repo_input)
                
                print("\n" + "=" * 70)
                print("📊 АНАЛИТИЧЕСКАЯ СВОДКА")
                print("=" * 70)
                print(summary)
                print("=" * 70)
                
                # Детальный вывод security issues
                analyzer.print_security_issues_details(repo_input)
                
                # Дополнительная статистика
                details = analyzer.get_detailed_report(repo_input)
                if details and 'issues' in details:
                    print("\n📈 ДОПОЛНИТЕЛЬНАЯ СТАТИСТИКА:")
                    print("-" * 40)
                    total_issues = details['issues']['total']
                    open_issues = details['issues']['open']
                    closed_issues = details['issues']['closed']
                    
                    if total_issues > 0:
                        close_rate = (closed_issues / total_issues) * 100
                        print(f"📊 Issues закрыто: {close_rate:.1f}%")
                    
                    oldest_open = details['issues']['oldest_open_date']
                    if oldest_open:
                        print(f"⏳ Самый старый открытый issue: {oldest_open}")
                    
                    print(f"🔒 Security issues: {details['issues']['security_issues_count']}")
                
                show_basic = input("\nПоказать основные метрики? (y/n): ").strip().lower()
                if show_basic == 'y':
                    data = analyzer.analyze_repository(repo_input)
                    print("\n📋 ОСНОВНЫЕ МЕТРИКИ:")
                    print("-" * 40)
                    print(f"📁 Репозиторий: {data['basic']['full_name']}")
                    print(f"⭐ Звёзды: {data['basic']['stars']:,}")
                    print(f"🍴 Форки: {data['basic']['forks']:,}")
                    print(f"💻 Язык: {data['basic']['language']}")
                    print(f"📅 Последнее обновление: {data['activity']['last_update']}")
                    print(f"👤 Обновление человеком: {data['activity']['last_human_update']}")
                    print(f"🔄 Активность (30 дней): {data['activity']['human_activity_30d']} коммитов")
                    print(f"🤖 Активность ботов: {data['activity']['bot_activity_ratio']}%")
                    print(f"📝 Всего issues (без PR): {data['issues']['total']:,}")
                    print(f"🔴 Открыто issues: {data['issues']['open']:,}")
                    print(f"🟢 Закрыто issues: {data['issues']['closed']:,}")
                    print(f"🔐 Security issues: {data['issues']['security_issues_count']}")
                
            except Exception as e:
                print(f"\n❌ Ошибка при анализе: {str(e)}")
                print("Попробуйте другой репозиторий или проверьте подключение.")
            
        except KeyboardInterrupt:
            print("\n\n👋 Программа завершена.")
            break
        except Exception as e:
            print(f"\n⚠️ Неожиданная ошибка: {str(e)}")

if __name__ == "__main__":
    main()