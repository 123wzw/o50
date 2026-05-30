import jieba
import jieba.analyse
from typing import List, Dict, Tuple
from collections import Counter
import re


class KeywordExtractor:
    def __init__(self, aviation_keywords: List[str]):
        self.aviation_keywords = aviation_keywords
        self._init_jieba()
    
    def _init_jieba(self):
        for keyword in self.aviation_keywords:
            jieba.add_word(keyword)
        
        jieba.suggest_freq(self.aviation_keywords, True)
    
    def extract_keywords(self, text: str, top_k: int = 10) -> List[Dict]:
        clean_text = self._clean_text(text)
        
        tfidf_keywords = self._extract_tfidf(clean_text, top_k * 2)
        rule_keywords = self._extract_rule_based(clean_text)
        
        combined = self._merge_keywords(tfidf_keywords, rule_keywords)
        
        ranked = self._rank_keywords(combined, clean_text)
        
        return ranked[:top_k]
    
    def _clean_text(self, text: str) -> str:
        text = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9\s]', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()
    
    def _extract_tfidf(self, text: str, top_k: int) -> List[Tuple[str, float]]:
        keywords = jieba.analyse.extract_tags(
            text,
            topK=top_k,
            withWeight=True,
            allowPOS=('n', 'vn', 'v', 'nr', 'ns', 'nt', 'nz')
        )
        return keywords
    
    def _extract_rule_based(self, text: str) -> List[Tuple[str, float]]:
        words = jieba.lcut(text)
        found_keywords = []
        
        for word in words:
            if word in self.aviation_keywords:
                found_keywords.append((word, 1.0))
        
        for keyword in self.aviation_keywords:
            if keyword in text and keyword not in [w[0] for w in found_keywords]:
                found_keywords.append((keyword, 0.8))
        
        return found_keywords
    
    def _merge_keywords(self, tfidf_keywords: List[Tuple[str, float]], 
                        rule_keywords: List[Tuple[str, float]]) -> Dict[str, float]:
        merged = {}
        
        for word, weight in tfidf_keywords:
            merged[word] = weight
        
        for word, weight in rule_keywords:
            if word in merged:
                merged[word] = max(merged[word], weight * 1.5)
            else:
                merged[word] = weight
        
        return merged
    
    def _rank_keywords(self, keywords: Dict[str, float], text: str) -> List[Dict]:
        words = list(jieba.lcut(text))
        word_freq = Counter(words)
        
        ranked = []
        for word, base_weight in keywords.items():
            freq = word_freq.get(word, 0)
            position_score = 1.0 + (freq * 0.1)
            final_score = base_weight * position_score
            
            is_aviation = word in self.aviation_keywords
            category = self._categorize_keyword(word)
            
            ranked.append({
                "keyword": word,
                "weight": round(final_score, 4),
                "is_domain": is_aviation,
                "category": category
            })
        
        ranked.sort(key=lambda x: x["weight"], reverse=True)
        return ranked
    
    def _categorize_keyword(self, keyword: str) -> str:
        categories = {
            "engine": ["发动机", "引擎", "涡轮", "风扇", "压气机", "燃烧室", "涡轮叶片"],
            "landing_gear": ["起落架", "轮子", "刹车", "轮胎", "减震"],
            "hydraulic": ["液压", "油泵", "阀门", "管路"],
            "avionics": ["电子", "航电", "传感器", "控制器", "计算机"],
            "fuel": ["燃油", "油箱", "喷嘴"],
            "fault": ["故障", "异常", "失效", "损坏", "泄漏", "振动", "噪音", "过热", "冒烟", "着火", "停机"],
            "warning": ["警告", "报警", "指示灯", "代码"],
            "maintenance": ["维修", "更换", "检查", "校准", "测试"]
        }
        
        for cat, words in categories.items():
            if keyword in words:
                return cat
        return "general"


def get_keyword_extractor(aviation_keywords: List[str]) -> KeywordExtractor:
    return KeywordExtractor(aviation_keywords)
