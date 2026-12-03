<map version="1.0.1">
  <node TEXT="Водная среда обитания">
    <node TEXT="Характеристика среды" POSITION="right" GOLD_RELATION="has_property">
      <node TEXT="Плотность воды высокая (~1000 кг/м³)" GOLD_RELATION="has_property">
        <node TEXT="Поддержка тела (невесомость)" GOLD_RELATION="causes"/>
        <node TEXT="Обтекаемая форма тела у животных" GOLD_RELATION="causes"/>
      </node>
      <node TEXT="Температурный режим" GOLD_RELATION="has_property">
        <node TEXT="Малые колебания температуры" GOLD_RELATION="has_property"/>
        <node TEXT="Вода медленно нагревается и остывает" GOLD_RELATION="has_property"/>
      </node>
      <node TEXT="Световой режим" GOLD_RELATION="has_property">
        <node TEXT="Свет проникает на глубину до 200 м" GOLD_RELATION="has_property"/>
        <node TEXT="Зона фотосинтеза (верхние слои)" GOLD_RELATION="has_part"/>
        <node TEXT="Глубинная зона — без света" GOLD_RELATION="has_part"/>
      </node>
      <node TEXT="Кислородный режим" GOLD_RELATION="has_property">
        <node TEXT="Кислорода меньше, чем в воздухе" GOLD_RELATION="has_property"/>
        <node TEXT="Содержание зависит от глубины и температуры" GOLD_RELATION="has_property"/>
      </node>
      <node TEXT="Солевой состав" GOLD_RELATION="has_property">
        <node TEXT="Морская вода — ~35 г/л солей" GOLD_RELATION="has_example"/>
        <node TEXT="Пресная вода — менее 1 г/л" GOLD_RELATION="has_example"/>
      </node>
      <node TEXT="Давление" GOLD_RELATION="has_property">
        <node TEXT="Растёт с глубиной" GOLD_RELATION="has_property"/>
      </node>
    </node>
    <node TEXT="Экологические группы гидробионтов" POSITION="right" GOLD_RELATION="has_part">
      <node TEXT="Планктон" GOLD_RELATION="has_example">
        <node TEXT="Фитопланктон" GOLD_RELATION="has_example"/>
        <node TEXT="Зоопланктон" GOLD_RELATION="has_example"/>
        <node TEXT="Бактериопланктон" GOLD_RELATION="has_example"/>
      </node>
      <node TEXT="Нектон" GOLD_RELATION="has_example">
        <node TEXT="Активно плавающие животные" GOLD_RELATION="has_property"/>
        <node TEXT="Рыбы, киты, дельфины, кальмары" GOLD_RELATION="has_example"/>
      </node>
      <node TEXT="Бентос" GOLD_RELATION="has_example">
        <node TEXT="Донные организмы" GOLD_RELATION="has_property"/>
        <node TEXT="Моллюски, черви, ракообразные" GOLD_RELATION="has_example"/>
      </node>
      <node TEXT="Нейстон" GOLD_RELATION="has_example">
        <node TEXT="Организмы у поверхности воды" GOLD_RELATION="has_property"/>
      </node>
      <node TEXT="Перифитон" GOLD_RELATION="has_example">
        <node TEXT="Организмы на подводных предметах" GOLD_RELATION="has_property"/>
      </node>
    </node>
    <node TEXT="Адаптации организмов" POSITION="left" GOLD_RELATION="has_part">
      <node TEXT="Морфологические" GOLD_RELATION="has_example">
        <node TEXT="Обтекаемая форма тела" GOLD_RELATION="has_example"/>
        <node TEXT="Плавники, ласты, хвост" GOLD_RELATION="has_example"/>
        <node TEXT="Жабры" GOLD_RELATION="has_example"/>
        <node TEXT="Покровы тела (слизь, чешуя)" GOLD_RELATION="has_example"/>
      </node>
      <node TEXT="Физиологические" GOLD_RELATION="has_example">
        <node TEXT="Осморегуляция" GOLD_RELATION="has_example"/>
        <node TEXT="Дыхание растворённым кислородом" GOLD_RELATION="has_example"/>
        <node TEXT="Плавательный пузырь" GOLD_RELATION="has_example"/>
      </node>
      <node TEXT="Поведенческие" GOLD_RELATION="has_example">
        <node TEXT="Миграции" GOLD_RELATION="has_example"/>
        <node TEXT="Стайное поведение" GOLD_RELATION="has_example"/>
      </node>
      <node TEXT="Анатомические" GOLD_RELATION="has_example">
        <node TEXT="Развитая мускулатура" GOLD_RELATION="has_example"/>
        <node TEXT="Скелетные приспособления" GOLD_RELATION="has_example"/>
      </node>
    </node>
    <node TEXT="Экологические факторы" POSITION="left" GOLD_RELATION="has_part">
      <node TEXT="Абиотические" GOLD_RELATION="has_example">
        <node TEXT="Освещённость" GOLD_RELATION="has_example"/>
        <node TEXT="Температура" GOLD_RELATION="has_example"/>
        <node TEXT="Солёность" GOLD_RELATION="has_example"/>
        <node TEXT="Кислород" GOLD_RELATION="has_example"/>
        <node TEXT="Давление" GOLD_RELATION="has_example"/>
        <node TEXT="Течения" GOLD_RELATION="has_example"/>
      </node>
      <node TEXT="Биотические" GOLD_RELATION="has_example">
        <node TEXT="Хищничество" GOLD_RELATION="has_example"/>
        <node TEXT="Конкуренция" GOLD_RELATION="has_example"/>
        <node TEXT="Симбиоз" GOLD_RELATION="has_example"/>
      </node>
    </node>
    <node TEXT="Зоны водоёма" POSITION="right" GOLD_RELATION="has_part">
      <node TEXT="Литораль (прибрежная зона)" GOLD_RELATION="has_part">
        <node TEXT="Хорошая освещённость" GOLD_RELATION="has_property"/>
        <node TEXT="Высокое разнообразие жизни" GOLD_RELATION="has_property"/>
      </node>
      <node TEXT="Пелагиаль (толща воды)" GOLD_RELATION="has_part">
        <node TEXT="Открытая вода" GOLD_RELATION="has_part"/>
        <node TEXT="Планктон и нектон" GOLD_RELATION="associated_with"/>
      </node>
      <node TEXT="Бенталь (дно)" GOLD_RELATION="has_part">
        <node TEXT="Донные организмы (бентос)" GOLD_RELATION="associated_with"/>
      </node>
      <node TEXT="Абиссаль (глубины)" GOLD_RELATION="has_part">
        <node TEXT="Отсутствие света" GOLD_RELATION="has_property"/>
        <node TEXT="Своеобразные организмы" GOLD_RELATION="associated_with"/>
      </node>
    </node>
    <node TEXT="Значение водной среды" POSITION="left" GOLD_RELATION="has_function">
      <node TEXT="Источник воды для живых организмов" GOLD_RELATION="has_function"/>
      <node TEXT="Среда жизни для гидробионтов" GOLD_RELATION="has_function"/>
      <node TEXT="Регулятор климата" GOLD_RELATION="has_function"/>
      <node TEXT="Хозяйственное значение" GOLD_RELATION="has_function"/>
    </node>
  </node>
</map>