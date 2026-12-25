import threading

import uno
import unohelper
from com.sun.star.beans import PropertyValue
from com.sun.star.lang import Locale, XServiceDisplayName, XServiceInfo, XServiceName
from com.sun.star.linguistic2 import ProofreadingResult, SingleProofreadingError, XProofreader

from siyaq.engine import open_best

NAME = "io.github.bilarabiya.siyaq"
SERVICE = "com.sun.star.linguistic2.Proofreader"
COUNTRIES = "AE BH DJ DZ EG IQ JO KM KW LB LY MA MR OM PS QA SA SD SO SY TD TN YE".split()
PROOFREADING = 2
RED, WAVE = 0xFF0000, 10


class Model:
    lock, ready = threading.Lock(), None

    @classmethod
    def get(cls):
        with cls.lock:
            if cls.ready is None:
                cls.ready = open_best()
            return cls.ready


def units(text, place):
    return place + sum(letter > "\uffff" for letter in text[:place])


class Checker(unohelper.Base, XProofreader, XServiceInfo, XServiceName, XServiceDisplayName):
    def __init__(self, context, *arguments):
        self.ignored, self.last = set(), (None, [])

    def getImplementationName(self):
        return NAME

    def supportsService(self, name):
        return name == SERVICE

    def getSupportedServiceNames(self):
        return (SERVICE,)

    def getServiceName(self):
        return NAME

    def getServiceDisplayName(self, locale):
        return "سياق" if locale.Language == "ar" else "Siyaq"

    def getLocales(self):
        return tuple(Locale("ar", country, "") for country in COUNTRIES)

    def hasLocale(self, locale):
        return locale.Language == "ar"

    def isSpellChecker(self):
        return False

    def ignoreRule(self, rule, locale):
        self.ignored.add(rule)

    def resetIgnoreRules(self):
        self.ignored.clear()

    def marks(self, text):
        if self.last[0] != text:
            found = []
            for mark in Model.get().check(text):
                start = units(text, mark["start"])
                found.append((start, units(text, mark["end"]) - start, mark["typed"], mark["offered"]))
            self.last = (text, found)
        return self.last[1]

    def doProofreading(self, document, text, locale, start, suggested_end, properties):
        end = units(text, len(text))
        errors = []
        if self.hasLocale(locale):
            for place, size, typed, offered in self.marks(text):
                rule = f"{typed}>{offered}"
                if start <= place < end and rule not in self.ignored:
                    errors.append(self.error(place, size, offered, rule))
        result = ProofreadingResult()
        result.aDocumentIdentifier = document
        result.aText = text
        result.aLocale = locale
        result.nStartOfSentencePosition = start
        result.nBehindEndOfSentencePosition = end
        result.nStartOfNextSentencePosition = end
        result.xProofreader = self
        result.aErrors = tuple(errors)
        return result

    def error(self, place, size, offered, rule):
        error = SingleProofreadingError()
        error.nErrorStart = place
        error.nErrorLength = size
        error.nErrorType = PROOFREADING
        error.aRuleIdentifier = rule
        error.aShortComment = "الأقرب في هذه الجملة"
        error.aFullComment = f"الكلمة صحيحة وحدها، والأقرب في هذه الجملة «{offered}»."
        error.aSuggestions = (offered,)
        error.aProperties = tuple(self.property(name, value) for name, value in (("LineColor", RED), ("LineType", WAVE)))
        return error

    def property(self, name, value):
        found = PropertyValue()
        found.Name = name
        found.Value = uno.Any("short", value) if name == "LineType" else value
        return found


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(Checker, NAME, (SERVICE,))
